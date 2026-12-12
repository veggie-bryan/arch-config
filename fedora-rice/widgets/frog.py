#!/usr/bin/python3
import math,os,time,random,fcntl,sys,cairo
from pathlib import Path
colors={'#':'071d30','g':'49cf8c','l':'a3ef75','h':'e0ff9d','s':'159580','d':'166366','b':'fff1ba','a':'ffce83','w':'fffef1','p':'ff8c9e','v':'9772e4','u':'d7b5ff','r':'ff557e'}
def paint(c,x,y,face=1,lift=0,pose='sit',blink=False,heart=0,scale=3):
    c.save();c.set_antialias(cairo.ANTIALIAS_NONE)
    c.translate(round(x),round(y));c.scale(face*scale,scale)
    def box(k,x,y,w=1,h=1):
        c.set_source_rgb(*(n/255 for n in bytes.fromhex(colors[k])));c.rectangle(x,y,w,h);c.fill()
    def sprite(x,y,rows):
        for j,row in enumerate(rows):
            for i,k in enumerate(row):
                if k!='.':box(k,x+i,y+j)
    sw=10-int(lift/15)
    c.set_source_rgba(.01,.04,.12,.33);c.rectangle(-sw,-1,2*sw,2);c.rectangle(-sw+2,1,2*sw-4,1);c.fill()
    c.translate(0,-round(lift/scale))
    air=pose in ('rise','fall')
    squish={'crouch':3,'breathe':1,'rise':-2,'fall':-1}.get(pose,0)
    if air:
        sprite(-15,-6,['.......####','.....##ggs#','...##ggss##','###lgss##..','#gggs##....','###gs#.....','...##......'])
        sprite(3,-6,['.####..','#gggs#.','.##ggs#','..#sgg#','...##gs##','....#ggg#','.....###.'])
    else:
        for side in [-1,1]:
            c.save();c.scale(side,1)
            sprite(5,-7+min(squish,1),['.###..','#lgg#.','#gggs#','#ggss#','#sss#.','####..'])
            sprite(5,-3,['.####..','#gggg##','#ssggg#','#######'])
            c.restore()
    top=-10+squish
    box('#',-7,top,14,-top);box('s',-6,top,12,-top-1)
    box('g',-5,top,10,-top-2)
    box('a',-3,top+2,8,-top-3);box('b',-2,top+2,6,-top-4)
    box('#',-6,-1,12)
    for xx in [-5,3]:
        yy=-4 if not air else (-5 if pose=='rise' else -3)
        sprite(xx,yy,['#gg#','#lg#','#gs##','#ggg#','.###.'])
    c.translate(0,squish)
    if air: sprite(-14,-11,['####.......','#uuv#######','.##vvvvvvv#','...#######.'])
    else: sprite(-11,-10,['....####','..##uuv#','.#uuvv##','#uvv##..','####....'])
    sprite(-8,-11,['.##############.','#uuuuuuuuuuuuuv#','#vvvvvvvvvvvvvv#','.##############.'])
    c.translate(1 if air else 0,0)
    sprite(-4,-24,['.......###','##....#hl#','#l##.#llg#','#glg#gsg#.','.##sg##...','...#s#....','...#g#....'])
    sprite(-9,-20,['..####......####..','.#hllg#....#hllg#.','#hllgl######llglg#','#llgggllllllggggg#','#lggggggggggggggg#','#gggggggggggggggg#','#gggggggggggggggg#','#gggggggggggggggg#','.sggggggggggggggs.','.#ssggggggggggss#.','..##############..'])
    box('#',-9,-12);box('#',8,-12)
    for eye in [-6,5]:
        if blink:box('#',eye-1,-15,4)
        else:
            box('#',eye,-18,2,5);box('#',eye-1,-17,4,3);box('w',eye,-17);box('w',eye+1,-16)
        box('p',eye-1,-13,3)
    box('#',-2,-14);box('#',3,-14);box('#',-1,-13,4)
    if heart:
        sprite(5,-26-int(heart*7),['.##.##.','#pp#rr#','#pwrrr#','#prrrr#','.#rrr#.','..#r#..','...#...'])
    c.restore()
lock=open(Path(os.environ['XDG_RUNTIME_DIR'])/'frogbot-pet.lock','w')
try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError:sys.exit()
os.environ.update(GDK_BACKEND='x11',GDK_SCALE='1')
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk,Gdk,GLib,GLibUnix
import signal
class Pet:
    def __init__(self):
        w=self.w=Gtk.Window()
        w.set_title('Frogbot Pixel Frog');w.set_decorated(False);w.set_resizable(False)
        w.set_visual(w.get_screen().get_rgba_visual());w.set_app_paintable(True)
        w.set_accept_focus(False);w.set_focus_on_map(False);w.set_skip_taskbar_hint(True);w.set_skip_pager_hint(True)
        w.set_keep_below(True);w.stick()
        w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.x=0;self.face=1;self.pose='sit';self.lift=0;self.blink=False;self.heart=0
        self.paused=False;self.start=None;self.petted=-10;self.burst=2
        self.next_blink=time.monotonic()+2;self.next_hop=time.monotonic()+1.2
        self.align()
        w.connect('draw',self.draw);w.connect('button-press-event',self.click)
        w.get_screen().connect('monitors-changed',self.align)
        w.connect('destroy',Gtk.main_quit)
        w.realize();self.hitbox();w.show_all();self.tick()
        GLib.timeout_add_seconds(2,self.follow_dock)
    def follow_dock(self):
        monitor=Gdk.Display.get_default().get_primary_monitor()
        r=monitor.get_workarea()
        bounds=monitor.get_geometry()
        r.height=min(r.height,bounds.y+bounds.height-84-r.y)
        if self.bottom!=r.y+r.height:
            self.bottom=r.y+r.height
            self.w.move(r.x,self.bottom-230)
        return True
    def align(self,*_):
        monitor=Gdk.Display.get_default().get_primary_monitor()
        r=monitor.get_workarea()
        bounds=monitor.get_geometry()
        r.height=min(r.height,bounds.y+bounds.height-84-r.y)
        self.width=r.width;self.x=int(self.width*.44);self.start=None
        self.w.set_size_request(self.width,230);self.w.resize(self.width,230)
        self.bottom=r.y+r.height;self.w.move(r.x,self.bottom-230)
        if self.w.get_realized():self.hitbox();self.w.queue_draw()
    def hitbox(self):
        x=round(self.x);y=212-round(self.lift)
        region=cairo.Region(cairo.RectangleInt(x-28,y-60,56,63))
        region.union(cairo.RectangleInt(x-36,y-21,72,24))
        region.union(cairo.RectangleInt(x-13,y-73,29,16))
        self.w.input_shape_combine_region(region)
    def click(self,w,e):
        if e.type!=Gdk.EventType.BUTTON_PRESS:return False
        t=time.monotonic()
        if e.button==3:
            self.paused=not self.paused
            self.next_hop=t+.4
        elif e.button==1:
            self.petted=t
            if self.start is None:self.next_hop=t+1.7
        return True
    def tick(self):
        t=time.monotonic();old=(self.x,self.lift,self.pose,self.blink,self.heart)
        if t>self.next_blink+.14:self.next_blink=t+random.uniform(2.4,6)
        self.blink=t>=self.next_blink
        self.heart=(t-self.petted)/1.35 if t-self.petted<1.35 else 0
        if self.start is None and not self.paused and t>=self.next_hop and not self.heart:
            dist=random.randint(100,225)
            if random.random()<.12:self.face*=-1
            if self.x+self.face*dist not in range(52,self.width-52):self.face*=-1
            self.start=t;self.origin=self.x;self.dx=dist*self.face
            self.height=random.randint(54,99);self.duration=math.sqrt(8*self.height/1500)
        if self.start is not None:
            u=(t-self.start-.14)/self.duration
            if u<0:self.pose='crouch'
            elif u<1:
                self.x=round(self.origin+self.dx*u);self.lift=round(4*self.height*u*(1-u))
                self.pose='rise' if u<.5 else 'fall'
            else:
                self.x=self.origin+self.dx;self.lift=0;self.pose='crouch'
                if u>1+.12/self.duration:
                    self.start=None;self.burst-=1
                    if self.burst>0:self.next_hop=t+random.uniform(.28,.7)
                    else:self.next_hop=t+random.uniform(4,9);self.burst=random.randint(1,3)
        else:self.pose='breathe' if t%2.2<.85 else 'sit'
        if old!=(self.x,self.lift,self.pose,self.blink,self.heart):
            if old[:2]!=(self.x,self.lift):self.hitbox()
            self.w.queue_draw_area(min(old[0],self.x)-58,0,116+abs(self.x-old[0]),230)
        GLib.timeout_add(32 if self.start is not None else 75,self.tick)
        return False
    def draw(self,w,c):
        c.set_operator(cairo.OPERATOR_SOURCE);c.set_source_rgba(0,0,0,0);c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        paint(c,self.x,212,self.face,self.lift,self.pose,self.blink,self.heart)
        return True
if __name__=='__main__':
    pet=Pet()
    GLibUnix.signal_add(GLib.PRIORITY_DEFAULT,signal.SIGTERM,Gtk.main_quit)
    Gtk.main()
