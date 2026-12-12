#!/usr/bin/python3
"""Private, read-only Notion project summary for the Night Owl desktop."""
import fcntl, json, os, sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
os.environ.update(GDK_BACKEND='x11', GDK_SCALE='1')
import gi
gi.require_version('Gtk','3.0')
gi.require_version('Gdk','3.0')
from gi.repository import Gdk, Gtk, GLib, Pango
DATA=Path.home()/'.local/share/nightowl-projects/snapshot.json'
RANK={'Active':0,'Waiting':1,'Maintenance':2,'Parked':3,'Done':4}
CSS=b'''
window {background-color: transparent;}
#project-card {background-color: rgba(1,22,39,0.78); border-radius: 26px; padding: 13px 16px;}
#project-card label {color: #d6deeb; font-family: "Noto Sans";}
#project-card #heading {font-size: 17px; font-weight: 700; color: #d6deeb;}
#project-card #title {font-weight: 700; font-size: 13px; color:#d6deeb;}
#project-card #note {font-size: 11px; color:#a8b7cd;}
#project-card #meta {font-size: 10px; color:#9aadc4;}
#project-card #Active {color:#7fdbca; font-size:10px;}
#project-card #Waiting {color:#ecc48d; font-size:10px;}
#project-card #Maintenance {color:#82aaff; font-size:10px;}
#project-card #Parked, #project-card #Done {color:#a8b7cd; font-size:10px;}
#project-card button {padding:0; min-height:0; background:none; border:none; box-shadow:none;}
#project-card button label {color:#82aaff; font-size:11px;}
'''
def notion_url(url):
    if not isinstance(url,str):
        return None
    u=urlparse(url)
    return url if u.scheme=='https' and u.netloc=='app.notion.com' and u.path.startswith('/p/') else None
def read():
    obj=json.loads(DATA.read_text())
    if obj.get('version')!=1 or not notion_url(obj.get('dashboard')) or not isinstance(obj.get('projects'),list):
        raise ValueError('Invalid project snapshot')
    return obj
def label(text,name,align=0):
    out=Gtk.Label(label=text,xalign=align)
    out.set_name(name)
    return out
class Panel:
    def __init__(self):
        self.seen=None
        self.win=Gtk.Window(title='Night Owl Projects')
        self.win.set_visual(self.win.get_screen().get_rgba_visual())
        self.win.set_app_paintable(True)
        self.win.set_decorated(False)
        self.win.set_resizable(False)
        self.win.set_skip_taskbar_hint(True)
        self.win.set_skip_pager_hint(True)
        self.win.set_accept_focus(False)
        self.win.set_focus_on_map(False)
        self.win.set_keep_below(True)
        self.win.stick()
        self.win.connect('destroy',Gtk.main_quit)
        self.win.connect('size-allocate',self.align)
        self.win.get_screen().connect('monitors-changed',self.align)
        provider=Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(self.win.get_screen(),provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.refresh()
        self.win.show_all()
        GLib.idle_add(self.align)
        GLib.timeout_add_seconds(15,self.refresh)
    def align(self,*_):
        m=Gdk.Display.get_default().get_primary_monitor()
        if m:
            r=m.get_workarea()
            g=m.get_geometry()
            bottom=min(r.y+r.height,g.y+g.height-96)
            top=max(r.y,min(g.y+640,bottom-270))
            width=min(460,r.width)
            box=self.win.get_child()
            if box and (box.get_size_request().width,box.get_size_request().height)!=(width,bottom-top):
                box.set_size_request(width,bottom-top)
                self.win.resize(width,bottom-top)
            self.win.move(r.x+max(0,r.width-width-20),top)
        return False
    def refresh(self):
        try:
            stamp=DATA.stat().st_mtime_ns
            if self.seen==stamp:
                return True
            obj=read()
        except (OSError,ValueError):
            if self.seen is not None:
                return True
            stamp=-1
            obj={'projects':[],'dashboard':None,'updated_at':None}
        self.seen=stamp
        box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
        box.set_name('project-card')
        box.set_size_request(460,-1)
        header=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=10)
        header.pack_start(label('Projects','heading'),True,True,0)
        if obj['dashboard']:
            header.pack_end(Gtk.LinkButton(uri=obj['dashboard'],label='Open Notion ↗'),False,False,0)
        box.pack_start(header,False,False,0)
        rows=sorted([x for x in obj['projects'] if isinstance(x,dict) and x.get('status') in RANK],key=lambda x:(RANK[x['status']],str(x.get('name','')).casefold()))
        scroll=Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        items=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=13)
        scroll.add(items)
        box.pack_start(scroll,True,True,0)
        for item in rows:
            row=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2)
            line=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=10)
            title=label(str(item.get('name','')), 'title')
            title.set_ellipsize(Pango.EllipsizeMode.END)
            line.pack_start(title,True,True,0)
            stat=item['status']
            line.pack_end(label(stat,stat,1),False,False,0)
            row.pack_start(line,False,False,0)
            note=label(str(item.get('next','') or 'No next action in Notion'), 'note')
            note.set_line_wrap(True)
            note.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            note.set_lines(2)
            note.set_ellipsize(Pango.EllipsizeMode.END)
            note.set_max_width_chars(54)
            row.pack_start(note,False,False,0)
            items.pack_start(row,False,False,0)
        if obj['updated_at']:
            updated=datetime.fromisoformat(obj['updated_at'].replace('Z','+00:00')).astimezone()
            footer=f"Notion · {len(obj['projects'])} tracked · Updated {updated:%b %d, %H:%M}"
        else:
            footer='Waiting for the first Notion update'
        box.pack_start(label(footer,'meta'),False,False,0)
        prev=self.win.get_child()
        if prev:
            self.win.remove(prev)
        self.win.add(box)
        box.show_all()
        self.win.queue_resize()
        GLib.idle_add(self.align)
        return True
if __name__=='__main__':
    if '--check' in sys.argv:
        data=read()
        print(f"Valid Notion snapshot: {len(data['projects'])} projects")
        sys.exit(0)
    lock=open(Path(os.environ['XDG_RUNTIME_DIR'])/'nightowl-projects.lock','w')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:sys.exit(0)
    panel=Panel()
    Gtk.main()
