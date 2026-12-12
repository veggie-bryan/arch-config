#!/usr/bin/python3
import os,sys,math,time,subprocess,threading,fcntl,json,datetime,urllib.request,ctypes as ct,signal
from pathlib import Path
from Xlib import X,display,error
import socket
from urllib.parse import urlencode
lock=open(Path(os.environ['XDG_RUNTIME_DIR'])/'nightowl-combined.lock','w')
try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError: sys.exit()
desktop_env=os.environ.copy()
os.environ.update(GDK_BACKEND='x11',GDK_SCALE='1')
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk,Gdk,GLib,Gio,GLibUnix
import cairo
try:d=display.Display()
except error.DisplayConnectionError:
    orig=socket.gethostname
    try:
        socket.gethostname=lambda:'fedora'
        d=display.Display()
    finally:socket.gethostname=orig
root=d.screen().root
def panel(name,h,width=460):
    w=Gtk.Window();w.set_title(name);w.set_decorated(False);w.set_resizable(False)
    w.set_visual(w.get_screen().get_rgba_visual());w.set_app_paintable(True)
    w.set_size_request(width,h);w.set_default_size(width,h);w.set_accept_focus(False);w.set_skip_taskbar_hint(True);w.set_skip_pager_hint(True)
    w.set_keep_below(True);w.stick()
    return w
viz=panel('Night Owl Spotify',280)
weather=panel('Night Owl Weather',196,740)
def align(*args):
    r=Gdk.Display.get_default().get_primary_monitor().get_geometry()
    x=r.x+r.width-480
    top=r.y+40
    viz.move(x,top);weather.move(r.x+20,top)
    for wid in root.get_full_property(d.intern_atom('_NET_CLIENT_LIST'),X.AnyPropertyType).value:
        w=d.create_resource_object('window',wid)
        try:
            if w.get_wm_name()=='Night Owl Stats':
                scale=Gdk.Display.get_default().get_primary_monitor().get_scale_factor()
                w.configure(x=scale*x,y=scale*(top+290));d.sync();break
        except error.BadWindow:pass
    return False
def background(c,h,width=460):
    c.set_operator(cairo.OPERATOR_SOURCE);c.set_source_rgba(0,0,0,0);c.paint()
    c.set_source_rgba(1/255,22/255,39/255,.78)
    for i,(x,y) in enumerate([(width-26,26),(width-26,h-26),(26,h-26),(26,26)]):
        c.arc(x,y,26,(i-1)*math.pi/2,i*math.pi/2)
    c.close_path();c.fill();c.set_operator(cairo.OPERATOR_OVER)
N=2048
fft=ct.CDLL('libfftw3f.so.3')
buf=(ct.c_float*N)();out=(ct.c_float*(N+2))()
fft.fftwf_plan_dft_r2c_1d.restype=ct.c_void_p
fft.fftwf_execute.argtypes=[ct.c_void_p]
plan=fft.fftwf_plan_dft_r2c_1d(N,buf,out,64)
window=[.5-.5*math.cos(2*math.pi*i/(N-1)) for i in range(N)]
edges=[2]
for i in range(1,53):edges.append(max(edges[-1]+1,round(2*450**(i/52))))
levels=[0.0]*52
peak=.001
def analyze(samples):
    global peak
    for i,v in enumerate(samples):buf[i]=v*window[i]
    fft.fftwf_execute(plan)
    power=[(out[i]**2+out[i+1]**2) for i in range(0,N,2)]
    vals=[math.sqrt(sum(power[a:b])/(b-a))*a**.34 for a,b in zip(edges,edges[1:])]
    peak=max(.02,peak*.97,max(vals))
    for i,val in enumerate(vals):
        t=min(1,(val/peak)**.58) if val>.002 else 0
        levels[i]+=(t-levels[i])*(.76 if t>levels[i] else .20)
gi.require_version('PangoCairo','1.0')
from gi.repository import GdkPixbuf,Pango,PangoCairo
bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
name='org.mpris.MediaPlayer2.spotify'
path='/org/mpris/MediaPlayer2'
iface=name.split('.spotify')[0]+'.Player'
player=Gio.DBusProxy.new_sync(bus,Gio.DBusProxyFlags.DO_NOT_AUTO_START,None,name,path,iface,None)
cover=None
cover_url=''
meta={}
playing=False
position=0
length=0
def load_cover(url):
    try:
        if not url.startswith(('https://i.scdn.co/','https://image-cdn-ak.spotifycdn.com/','https://mosaic.scdn.co/','https://image-cdn-fa.spotifycdn.com/')):return
        with urllib.request.urlopen(url,timeout=8) as f:raw=f.read(4*1024*1024)
        def done():
            global cover
            if url!=cover_url:return False
            loader=GdkPixbuf.PixbufLoader.new()
            loader.set_size(208,208);loader.write(raw);loader.close()
            cover=loader.get_pixbuf();viz.queue_draw();return False
        GLib.idle_add(done)
    except Exception as e:print('Album art:',type(e).__name__,flush=True)
def prop(k,fallback=None):
    v=player.get_cached_property(k)
    return v.unpack() if v is not None else fallback
launch_status=''
def spotify_open():
    global launch_status
    if launch_status=='Opening Spotify…':return
    if player.get_name_owner():
        bus.call(name,path,'org.mpris.MediaPlayer2','Raise',None,None,0,2000,None,None)
        return
    launch_status='Opening Spotify…'
    viz.queue_draw()
    try:
        subprocess.Popen(['/usr/bin/flatpak','run','com.spotify.Client'],env=desktop_env)
    except OSError:
        launch_status='Could not open Spotify · Click to retry'
        viz.queue_draw()
        return
    def check():
        global launch_status
        launch_status='' if player.get_name_owner() else 'Spotify did not open · Click to retry'
        viz.queue_draw()
        return False
    GLib.timeout_add_seconds(12,check)
def refresh_music(*args):
    global launch_status
    if player.get_name_owner(): launch_status=''

    global meta,playing,length,cover,cover_url,position
    meta=prop('Metadata',{}) if player.get_name_owner() else {}
    playing=prop('PlaybackStatus')=='Playing' and bool(player.get_name_owner())
    length=meta.get('mpris:length',0)
    url=meta.get('mpris:artUrl','')
    if url!=cover_url:
        cover_url=url;cover=None;position=0
        if url:threading.Thread(target=load_cover,args=(url,),daemon=True).start()
    viz.queue_draw()
def tick():
    if player.get_name_owner() and length:
        def got(obj,result):
            global position
            try:position=obj.call_finish(result).unpack()[0];viz.queue_draw()
            except GLib.Error:pass
        bus.call(name,path,'org.freedesktop.DBus.Properties','Get',GLib.Variant('(ss)',(iface,'Position')),None,Gio.DBusCallFlags.NO_AUTO_START,850,None,got)
    return True
def ink(c,h):
    c.set_source_rgb(*(b/255 for b in bytes.fromhex(h)))
def text(c,x,y,s,size,width,h='d6deeb',bold=False):
    l=PangoCairo.create_layout(c);l.set_text(str(s),-1);l.set_single_paragraph_mode(True)
    f=Pango.FontDescription('Noto Sans Bold' if bold else 'Noto Sans')
    f.set_absolute_size(size*Pango.SCALE);l.set_font_description(f);l.set_width(width*Pango.SCALE);l.set_ellipsize(Pango.EllipsizeMode.END)
    ink(c,h);c.move_to(x,y);PangoCairo.show_layout(c,l);c.new_path()
def stamp(t):
    n=max(0,int(t/1000000));return f'{n//60}:{n%60:02d}'
icons={}
def glyph(c,x,y,k,size,color):
    key=k,size,color
    if key not in icons:
        ic=Gtk.IconTheme.get_default().lookup_icon(k+'-symbolic',size*2,Gtk.IconLookupFlags.FORCE_SIZE)
        if not ic:return
        rgba=Gdk.RGBA();rgba.parse('#'+color)
        icons[key]=ic.load_symbolic(rgba,None,None,None)[0]
    c.save();c.translate(x-size/2,y-size/2);c.scale(.5,.5)
    Gdk.cairo_set_source_pixbuf(c,icons[key],0,0);c.paint();c.restore()
def draw_player(c):
    c.save();c.translate(0,-4)
    c.save()
    for i,(x,y) in enumerate([(112,34),(112,110),(36,110),(36,34)]):
        c.arc(x,y,14,(i-1)*math.pi/2,i*math.pi/2)
    c.close_path();c.clip()
    if cover:
        c.translate(22,20);c.scale(.5,.5);Gdk.cairo_set_source_pixbuf(c,cover,0,0);c.paint()
    else:
        ink(c,'1d3b53');c.paint();glyph(c,74,72,'audio-x-generic',40,'7fdbca')
    c.restore()
    text(c,144,17,meta.get('xesam:title') or 'Spotify',18,294,'eef6ff',True)
    text(c,144,44,', '.join(meta.get('xesam:artist',[])) or ('Ready to play' if player.get_name_owner() else launch_status or 'Click to open Spotify'),14,294,'abc5e5')
    for x,k,active in [(164,'media-playlist-shuffle',prop('Shuffle')),(226,'media-skip-backward',False),(356,'media-skip-forward',False),(418,'media-playlist-repeat-song' if prop('LoopStatus')=='Track' else 'media-playlist-repeat',prop('LoopStatus','None')!='None')]:
        glyph(c,x,97,k,19 if x in (164,418) else 22,'7fdbca' if active else 'd6deeb')
    ink(c,'7fdbca');c.arc(291,97,22,0,math.tau);c.fill()
    glyph(c,291,97,'media-playback-pause' if playing else 'media-playback-start',22,'011627')
    text(c,22,140,stamp(position),12,44,'abc5e5')
    text(c,404,140,stamp(length),12,50,'abc5e5')
    c.set_line_width(4);c.set_line_cap(cairo.LINE_CAP_ROUND)
    for frac,col in [(1,'34506b'),(min(1,position/max(1,length)),'7fdbca')]:
        ink(c,col);c.move_to(69,149);c.line_to(69+322*frac,149);c.stroke()
    c.restore()
def click(_,e):
    if e.button!=1 or e.type!=Gdk.EventType.BUTTON_PRESS:return False
    x,y=e.x,e.y+4
    if not player.get_name_owner() or y<68 or (x<136 and y<130):
        spotify_open();return True
    if 132<=y<=167 and 65<=x<=395 and length and prop('CanSeek'):
        target=int(length*min(1,max(0,(x-69)/322)))
        player.call('Seek',GLib.Variant('(x,)',(target-position,)),0,1500,None,None)
    if 70<=y<=124:
        for center,action in [(164,'Shuffle'),(226,'Previous'),(291,'PlayPause'),(356,'Next'),(418,'LoopStatus')]:
            if abs(x-center)>26:continue
            if action in ('Shuffle','LoopStatus'):
                val=GLib.Variant('b',not prop('Shuffle')) if action=='Shuffle' else GLib.Variant('s',{'None':'Playlist','Playlist':'Track','Track':'None'}.get(prop('LoopStatus'),'None'))
                bus.call(name,path,'org.freedesktop.DBus.Properties','Set',GLib.Variant('(ssv)',(iface,action,val)),None,0,1500,None,None)
            else:player.call(action,None,0,1500,None,None)
    return True
viz.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
viz.connect('button-press-event',click)
player.connect('g-properties-changed',refresh_music)
player.connect('notify::g-name-owner',refresh_music)
refresh_music();tick();GLib.timeout_add_seconds(1,tick)

def draw_audio(w,c):
    background(c,280)
    draw_player(c)
    grad=cairo.LinearGradient(22,0,438,0)
    for p,r,g,b in [(0,127,219,202),(.48,130,170,255),(1,199,146,234)]:grad.add_color_stop_rgb(p,r/255,g/255,b/255)
    c.set_source(grad);c.set_line_width(5);c.set_line_cap(cairo.LINE_CAP_ROUND)
    for i,v in enumerate(levels):
        x=26+i*8;y=1+v*42
        c.move_to(x,212-y);c.line_to(x,212+y)
    c.stroke();return True
proc=None
sink=None
def check_sink():
    global proc,sink
    try:
        target=subprocess.check_output(['pactl','get-default-sink'],timeout=2,text=True).strip()
    except Exception:target=''
    if target==sink and proc and proc.poll() is None:return True
    if proc and proc.poll() is None:proc.terminate()
    sink=target
    if target:
        proc=subprocess.Popen(['parec','--client-name=Night Owl Spectrum','--raw','-d',target+'.monitor','--rate=32000','--format=float32le','--channels=1','--latency-msec=40'],stdout=subprocess.PIPE)
        os.set_blocking(proc.stdout.fileno(),False)
    return True
recent=bytearray(4*N)
def frame():
    chunk=proc.stdout.read() if proc and proc.poll() is None else None
    if chunk:
        recent.extend(chunk);del recent[:-4*N]
        analyze(memoryview(recent).cast('f'))
    else:
        if max(levels)<.001:return True
        for i in range(52):levels[i]*=.84
    viz.queue_draw();return True
# Set optional local environment variables to enable a weather forecast.
lat=os.environ.get('NIGHTOWL_WEATHER_LAT')
lon=os.environ.get('NIGHTOWL_WEATHER_LON')
label_city=os.environ.get('NIGHTOWL_WEATHER_CITY', 'Weather')
params={'latitude':lat,'longitude':lon,'current':'temperature_2m,apparent_temperature,weather_code,is_day',
        'daily':'weather_code,temperature_2m_max,temperature_2m_min','temperature_unit':'fahrenheit',
        'timezone':'auto','forecast_days':8}
url='https://api.open-meteo.com/v1/forecast?'+urlencode(params) if lat and lon else None
data=None
cache=Path.home()/'.cache/nightowl-weather.json'
def load_weather():
    global data
    if url is None:return
    try:
        with urllib.request.urlopen(url,timeout=12) as response:j=json.load(response)
        assert len(j['daily']['time'])==8 and j['current']['temperature_2m'] is not None
        data=j;cache.write_text(json.dumps(j))
    except Exception as e:
        print('Weather refresh:',e,flush=True)
        if data is None and cache.exists():data=json.loads(cache.read_text())
    GLib.idle_add(weather.queue_draw)
def refresh():
    threading.Thread(target=load_weather,daemon=True).start();return True
def condition(code,day=True):
    if code<4:return [('Sunny' if day else 'Clear'),'Mostly clear','Partly cloudy','Overcast'][code]
    return 'Fog' if code<50 else 'Drizzle' if code<60 else 'Rain' if code<70 else 'Snow' if code<80 else 'Showers' if code<85 else 'Snow showers' if code<90 else 'Thunderstorms'
def draw_weather(w,c):
    background(c,196,740)
    def color(h):c.set_source_rgb(*(b/255 for b in bytes.fromhex(h)))
    def label(x,y,s,size=13,h='d6deeb',bold=False,anchor=0):
        c.new_path();color(h);c.select_font_face('Noto Sans',0,int(bold));c.set_font_size(size)
        c.move_to(x-c.text_extents(s).x_advance*anchor,y);c.show_text(s);c.new_path()
    def icon(x,y,code,day=True,scale=1):
        c.save();c.translate(x,y);c.scale(scale,scale)
        if code<=2:
            color('ffcb8b' if day else 'c792ea');c.arc(-4 if code else 0,-3 if code else 0,8,0,math.tau);c.fill()
            if day:
                c.set_line_width(1.7)
                for i in range(8):
                    a=i*math.pi/4;dx,dy=math.cos(a),math.sin(a)
                    c.move_to((-4 if code else 0)+10*dx,(-3 if code else 0)+10*dy);c.rel_line_to(2.5*dx,2.5*dy)
                c.stroke()
        if code:
            color('abc5e5')
            for i,j,k in [(-8,3,5),(0,0,8),(8,3,5)]:
                c.arc(i,j,k,0,math.tau);c.fill()
            c.rectangle(-8,3,16,5);c.fill()
            if code>=50:
                color('82aaff');c.set_line_width(2)
                for i in [-6,0,6]:c.move_to(i,10);c.rel_line_to(-2,4)
                c.stroke()
        c.restore()
    label(24,34,label_city,19,'eef6ff',True)
    if not data:
        label(24,58,'Waiting for forecast…');return True
    cur=data['current'];days=data['daily']
    label(24,57,'Open-Meteo  ·  '+cur['time'][11:16],12,'a0b6cb')
    icon(304,39,cur['weather_code'],cur['is_day'],1.5)
    label(340,52,f"{cur['temperature_2m']:.0f}°F",34,'7fdbca',True)
    label(716,33,condition(cur['weather_code'],cur['is_day']),16,'eef6ff',True,1)
    label(716,56,f"Feels like {cur['apparent_temperature']:.0f}°   H {days['temperature_2m_max'][0]:.0f}°   L {days['temperature_2m_min'][0]:.0f}°",13,'abc5e5',False,1)
    color('34506b');c.rectangle(24,76,692,1);c.fill()
    for i in range(1,min(8,len(days['time']))):
        x=370+(i-4)*100
        label(x,102,datetime.date.fromisoformat(days['time'][i]).strftime('%a %d'),13,'abc5e5',True,.5)
        icon(x,130,days['weather_code'][i])
        label(x-3,173,f"{days['temperature_2m_max'][i]:.0f}°",15,'eef6ff',True,1)
        label(x+4,173,f"{days['temperature_2m_min'][i]:.0f}°",14,'82aaff')
    return True
if __name__=='__main__':
    viz.connect('draw',draw_audio);weather.connect('draw',draw_weather)
    align();viz.show_all();weather.show_all()

    viz.get_screen().connect('monitors-changed',align)
    for delay in [1,4,10]:GLib.timeout_add_seconds(delay,align)
    refresh();GLib.timeout_add_seconds(900,refresh)
    check_sink();GLib.timeout_add_seconds(5,check_sink);GLib.timeout_add(34,frame)
    GLibUnix.signal_add(GLib.PRIORITY_DEFAULT,signal.SIGTERM,Gtk.main_quit)
    if '--test-open' in sys.argv:
        def test_open():
            e=Gdk.Event.new(Gdk.EventType.BUTTON_PRESS)
            e.window=viz.get_window();e.x=190;e.y=46;e.button=1
            print('Player click handled:',viz.emit('button-press-event',e),flush=True)
            return False
        GLib.timeout_add(350,test_open)
    try:Gtk.main()
    finally:
        if proc and proc.poll() is None:proc.terminate()
