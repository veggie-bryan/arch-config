#!/usr/bin/python3
import os,subprocess,shutil,socket,math,time,fcntl,collections
from pathlib import Path
from Xlib import X,display,protocol
env=os.environ.copy()
lock=open(Path(os.environ['XDG_RUNTIME_DIR'])/'nightowl-desktop.lock','w')
try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError: quit()
os.environ['GDK_BACKEND']='x11'
os.environ['GDK_SCALE']='1'
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk,Gdk,GLib
import cairo
from Xlib.error import DisplayConnectionError
try: d=display.Display()
except DisplayConnectionError:
    original=socket.gethostname
    try:
        socket.gethostname=lambda: "fedora"
        d=display.Display()
    finally: socket.gethostname=original
root=d.screen().root; atom=d.intern_atom
def send(w,name,*args):
    e=protocol.event.ClientMessage(window=w,client_type=atom(name),data=(32,list(args)+[0]*(5-len(args))))
    root.send_event(e,event_mask=X.SubstructureRedirectMask|X.SubstructureNotifyMask)
def find():
    for wid in root.get_full_property(atom('_NET_CLIENT_LIST'),X.AnyPropertyType).value:
        w=d.create_resource_object('window',wid)
        if w.get_wm_class()==('DesktopKitty','DesktopKitty'):return w
def coords():
    r=Gdk.Display.get_default().get_primary_monitor().get_geometry()
    return r.x+r.width-480,r.y+330
def terminal_rect():
    r=Gdk.Display.get_default().get_primary_monitor().get_geometry()
    scale=Gdk.Display.get_default().get_primary_monitor().get_scale_factor()
    side=min(740,r.height-266,r.width-580)*scale
    return scale*(r.x+20),scale*(r.y+246),max(560,side)
def round_window(w,side):
    from Xlib.ext import shape
    radius=26*Gdk.Display.get_default().get_primary_monitor().get_scale_factor()
    rows=[]
    for i in range(radius):
        inset=round(radius-math.sqrt(radius**2-(radius-i-.5)**2))
        for y in [i,side-i-1]:
            rows.append((inset,y,side-2*inset,1))
    rows.append((0,radius,side,side-2*radius))
    w.shape_rectangles(shape.SO.Set,shape.SK.Bounding,X.Unsorted,0,0,rows)
def place():
    w=find()
    if not w:return True
    x,y,side=terminal_rect()
    w.configure(x=x,y=y,width=side,height=side,stack_mode=X.Below)
    round_window(w,side)
    for s in ['BELOW','SKIP_TASKBAR','SKIP_PAGER']:
        send(w,'_NET_WM_STATE',1,atom('_NET_WM_STATE_'+s),0,1)
    send(w,'_NET_WM_DESKTOP',0xffffffff,1)
    d.sync()
    return False
if not find():
    x,y,side=terminal_rect()
    subprocess.Popen([shutil.which('kitty') or str(Path.home()/'.local/bin/kitty'),'--class','DesktopKitty','--title','Desktop Terminal','--position',f'{x}x{y}','-o','linux_display_server=x11','-o','hide_window_decorations=yes','-o','remember_window_size=no','-o',f'initial_window_width={side}','-o',f'initial_window_height={side}','-o','font_size=11.5','-o','window_padding_width=16','-o','background_opacity=0.78'],cwd=Path.home(),env=env)
tries=0
def attach():
    global tries
    tries+=1
    return tries<50 and place()
GLib.timeout_add(250,attach)
win=Gtk.Window();win.set_title('Night Owl Stats');win.set_decorated(False);win.set_resizable(False)
win.set_visual(win.get_screen().get_rgba_visual());win.set_app_paintable(True)
win.set_default_size(460,300);win.set_accept_focus(False);win.set_skip_taskbar_hint(True);win.set_skip_pager_hint(True)
win.set_keep_below(True);win.stick();win.move(*coords())
sensors={}
for path in Path('/sys/class/hwmon').glob('hwmon*/name'):
    try:
        name=path.read_text().strip()
        if name=='nvme': name=path.resolve().parents[1].name
        sensors[name]=path.parent/'temp1_input'
    except OSError: pass
def temperature(name):
    try: return f'{int(sensors[name].read_text())/1000:.0f}°C'
    except (OSError,KeyError,ValueError):return '—'
def rate(v):
    for unit in ['B','KiB','MiB','GiB']:
        if v<1024:break
        v/=1024
    return f'{v:.1f} {unit}/s' if v>=1 else '0 B/s'
hist=collections.deque([0]*80,maxlen=80)
last=None
def update():
    global last,stats,threads,heading,footer,traffic,drives
    now=time.monotonic()
    cpus=[]
    for s in Path('/proc/stat').read_text().splitlines():
        if not s.startswith('cpu'):break
        v=list(map(int,s.split()[1:9]));cpus.append((sum(v),sum(v[3:5])))
    net=[s.split(':')[1].split() for s in Path('/proc/net/dev').read_text().splitlines()[2:] if s.split(':')[0].strip()!='lo']
    counts=[sum(int(n[i]) for n in net) for i in [0,8]]
    io=[f.read_text().split() for f in Path('/sys/class/block').glob('nvme*n[0-9]/stat')]
    counts.extend(sum(int(n[i])*512 for n in io) for i in [2,6])
    before,old,prev=last or (now-1,cpus,counts)
    last=now,cpus,counts
    speeds=[rate(max(0,a-b)/max(.01,now-before)) for a,b in zip(counts,prev)]
    usage=[max(0,min(1,1-(idle-j)/(total-t))) if total>t else 0 for (total,idle),(t,j) in zip(cpus,old)]
    cpu=usage[0];threads=usage[1:];hist.append(cpu)
    mem={s.split(':')[0]:int(s.split()[1]) for s in Path('/proc/meminfo').read_text().splitlines()}
    used=mem['MemTotal']-mem['MemAvailable'];disk=shutil.disk_usage(Path.home())
    swap=mem['SwapTotal']-mem['SwapFree']
    stats=[('RAM',used/mem['MemTotal'],f"{used/1048576:.1f} / {mem['MemTotal']/1048576:.1f} GiB",'82aaff'),
           ('Swap',swap/max(1,mem['SwapTotal']),f"{swap/1048576:.1f} / {mem['SwapTotal']/1048576:.1f} GiB",'ffcb8b'),
           ('Disk',disk.used/disk.total,f'{disk.used/2**30:.1f} GiB / {disk.total/2**40:.2f} TiB','c792ea')]
    uptime=int(float(Path('/proc/uptime').read_text().split()[0]))
    heading=f"CPU   {cpu:.1%}    {temperature('k10temp')}"
    footer=f"Up {uptime//3600}h {uptime//60%60:02d}m     Load  {os.getloadavg()[0]:.2f}"
    traffic=[('Network','Down  '+speeds[0],'Up  '+speeds[1]),('Drives','Read  '+speeds[2],'Write  '+speeds[3])]
    drives='    '.join(f"NVMe {i}   {temperature('nvme'+str(i))}" for i in (0,1))
    win.queue_draw();return True
def draw(_,c):
    def color(h,a=1):c.set_source_rgba(*(v/255 for v in bytes.fromhex(h)),a)
    def label(x,y,s,h='d6deeb',size=13,bold=False,right=False):
        color(h);c.select_font_face('Noto Sans',0,int(bold));c.set_font_size(size)
        c.move_to(x-(c.text_extents(s).x_advance if right else 0),y);c.show_text(s)
    c.set_operator(cairo.OPERATOR_SOURCE);color('011627',0);c.paint()
    for i,(x,y) in enumerate([(434,26),(434,274),(26,274),(26,26)]):c.arc(x,y,26,(i-1)*math.pi/2,i*math.pi/2)
    c.close_path();color('011627',.78);c.fill();c.set_operator(cairo.OPERATOR_OVER)
    label(22,32,socket.gethostname(),'d6deeb',17,True)
    label(438,32,heading,'7fdbca',14,True,True)
    c.new_path();color('7fdbca');c.set_line_width(2)
    for i,v in enumerate(hist):c.line_to(23+i*414/79,71-33*v)
    c.stroke()
    step=416/max(1,len(threads))
    for i,v in enumerate(threads):
        x=22+step*i
        color('1d3b53');c.rectangle(x,81,step-3,18);c.fill()
        color('7fdbca');c.rectangle(x,99,step-3,-max(1,18*v));c.fill()
    for i,(name,v,detail,h) in enumerate(stats):
        y=124+i*26
        label(22,y,name,'d6deeb',13,True)
        c.set_line_width(5);c.set_line_cap(cairo.LINE_CAP_ROUND)
        for frac,col in [(1,'1d3b53'),(v,h)]:
            color(col);c.move_to(77,y-5);c.line_to(77+200*frac,y-5);c.stroke()
        label(438,y,detail,h,13,True,True)
    for i,(name,a,b) in enumerate(traffic):
        y=206+i*24
        label(22,y,name,'d6deeb',13,True);label(246,y,a,'7fdbca',13,False,True);label(438,y,b,'82aaff',13,False,True)
    color('82aaff',.35);c.rectangle(22,244,416,1);c.fill()
    label(22,274,drives,'d6deeb',12);label(438,274,footer,'d6deeb',12,False,True)
    return True
win.connect('draw',draw);win.connect('destroy',Gtk.main_quit)
def align(*_):
    win.move(*coords());place()
win.get_screen().connect('monitors-changed',align)
update();GLib.timeout_add_seconds(2,update);win.show_all();Gtk.main()
