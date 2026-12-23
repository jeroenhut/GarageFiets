"""Drie fictieve voorbeeldritten. Zelfde wereldbouwer, zonder netwerk, echte GPX-indeling."""
import math,json,shutil,subprocess,sys
from pathlib import Path
from unittest.mock import patch
import numpy as np
from app.route import route_from_coords,R_EARTH
from app.terrain import compute_shelter,compute_surface
from app3d.world import build_world
from app3d import landcover,far,kaart
D=Path(__file__).parent
PRESETS={
'Veldzoom':(53.05,6.41,7,0,1800,'Lage Landen','Baksteen, goudgele akkers en een bosrand',
            ('wheat','barley','maize','roots','meadow','rape','orchard','wheat')),
'Bergweide':(47.29,11.38,862,1,1990,'Alpen','Houten balkons, groene hellingen en naaldbos',
            ('meadow','barley','meadow','maize','orchard','meadow','meadow','wheat')),
'Sierra':(38.26,-4.24,403,2,1930,'Iberisch schiereiland','Kalkwitte gevels, olijfbomen en zonnebloemen',
            ('sunflower','olive','vineyard','wheat','barley','olive','sunflower','vineyard'))}
def build(name):
    lat,lon,alt,idx,length,style,desc,crops=PRESETS[name]
    out=D/name.lower()
    rng=np.random.default_rng(9453+idx)
    east=math.degrees(1/R_EARTH)/math.cos(math.radians(lat));north=math.degrees(1/R_EARTH)
    curve=lambda s:(24+idx*7)*np.sin(s/(147-idx*9))+(13+idx*1.1)*np.sin(s/(62+idx*8)+idx)-13*np.sin(idx)
    def xy(s,q):
        t=math.atan((curve(s+1)-curve(s-1))*.5)
        return curve(s)+q*math.cos(t),s-q*math.sin(t)
    def ll(x,y):return dict(lat=lat+north*y,lon=lon+east*x)
    class DemoDEM:
        def sample(self,la,lo):
            x=(np.asarray(lo)-lon)/east;y=(np.asarray(la)-lat)/north
            f=lambda a:np.maximum(abs(a)-60,0)
            hills=np.hypot(f(x),f(np.maximum(0,abs(y-length*.5)-length*.5)))
            h=alt+np.sin(y/145+idx)*[1.05,6,5][idx]+y*[.002,.027,.012][idx]+np.sin(x/61)*[.42,2.,1.4][idx]
            v=np.sin(x/172+y/198)*.078+np.sin(y/390+idx)*.14+np.cos(x/370)*.21+np.sin(.003*y+.004*x)*.28
            v+=.061*np.sin(y/83+x/52)+.03*np.sin(y/50-x/29)
            if idx==1:
                # Geleidelijke flanken met twee verspringende bergkammen, een lager zadel voor de rijder.
                side=f(x)
                ahead=f(np.maximum(0,abs(y-length*.5)-length*.5))
                crest=np.hypot(side,ahead*.66)
                gain=.23+.079*np.sin(.0027*y+.0019*x)+.046*np.sin(.005*x-.0023*y)
                near=side*.19*(1+.35*np.sin(y/140+x/80))
                far=np.minimum(crest,3390)*(gain+.076*v)
                fold=np.clip((crest-175)/400,0,1)
                h+=near*(1-fold)+far*fold
                h+=np.clip(crest/1800,0,1)**1.4*(54*np.sin(.012*x+.016*y)+27*np.sin(.023*y-.029*x)+18*np.cos(.049*x+.011*y))
                h+=np.minimum(1,crest/1350)**2*420*np.exp(-((y-4550)/1050)**2-((x-1030)/1180)**2)
            else:
                h+=np.minimum(hills,3200)*[.007,0,.17][idx]*(1+v)
            return h
    dem=DemoDEM();coords=[]
    for s in np.arange(0,length+1,5):
        d=ll(*xy(s,0));coords.append([d['lon'],d['lat'],float(dem.sample(d['lat'],d['lon']))])
    rt=route_from_coords(coords,name+' · Europa')
    els=[]
    def way(tags,ps):
        els.append(dict(type='way',id=100000*(1+idx)+len(els),tags=tags,geometry=[ll(*p) for p in ps]))
    def node(tags,s,q):els.append(dict(type='node',id=2000000+len(els),tags=tags,**ll(*xy(s,q))))
    def strip(t,a,b,l,r):
        ps=[xy(j,l) for j in np.linspace(a,b,24)]+[xy(j,r) for j in np.linspace(b,a,24)]
        way(t,ps+[ps[0]])
    def house(s,q,w,h,b,**kw):
        x,y=xy(s,q)
        t=math.atan((curve(s+1)-curve(s-1))*.5)+rng.uniform(-.067,.067)
        pts=[(x+u*w*.5*math.sin(t)+v*h*.5*math.cos(t),y+u*w*.5*math.cos(t)-v*h*.5*math.sin(t)) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        way(dict(building=b,**kw),pts+[pts[0]])
    way(dict(highway='tertiary' if idx==0 else 'unclassified',width='6.1',surface='asphalt',name=('Molenweg','Kapellenberg','Camino del Encinar')[idx]),[xy(s,0) for s in range(-50,length+70,7)])
    for side in (-1,1):
        for j,(a,b) in enumerate([(-100,58),(357,615),(615,801),(801,970),(1187,1378),(1378,1572),(1572,length+150)]):
            c=crops[(j+(2 if side<0 else 0)-1)%8]
            tags=dict(landuse='farmland',crop=c)
            if c in ('orchard','olive'):tags=dict(landuse='orchard',trees='olive_trees' if c=='olive' else 'apple_trees')
            if c in ('meadow','vineyard'):tags=dict(landuse=c)
            strip(tags,a,b,side*6,side*155)
        strip(dict(landuse='residential'),60,356,side*5,side*55)
        strip(dict(landuse='forest',leaf_type='needleleaved' if idx==1 else 'broadleaved'),970,1187,side*6,side*142)
        for a,b in [(-120,215),(361,571),(642,825),(849,1129),(1195,1480),(1530,length+130)]:
            way(dict(landuse='forest',leaf_type='needleleaved' if idx==1 else 'mixed'),
                [(side*q,s) for q,s in [(186,a),(257,a-32),(282,b),(183,b+24),(186,a)]])
        for a,b in [(475,540),(910,963),(1189,1270),(1488,1572)]:
            if side==1 and a==475:continue
            way(dict(natural='tree_row'),[xy(s,side*8.15) for s in range(a,b,24)])
        for k,s in enumerate(np.arange(83+(side+1)*4,353,20 if idx==1 else 17)):
            if (k==6 or k==7) and side==-1:continue
            if k in (3,10) and side==1:continue
            w=rng.uniform(7.,12.6);dep=rng.uniform(9.8,14.4);setback=rng.uniform(6.7,10.8)+(idx==1)*3
            typ='retail' if k in (1,9) else ('apartments' if k==12 else 'house')
            tags={}
            if k%4==0:tags['building:levels']=str(1+k%3)
            if k in (3,8):tags['roof:material']='slate' if idx!=2 else 'tiles'
            if k%5==1:tags['building:material']=['brick','wood','plaster'][idx]
            house(s,side*(setback+.5*dep),w,dep,typ,**tags)
            if k%3:way(dict(barrier='hedge' if k%2 else 'fence'),[xy(s-6,side*5.93),xy(s-.6,side*5.93)])
            if k%3==0:node(dict(highway='street_lamp'),s-1,side*4.85)
            if k%2==0:node(dict(natural='tree',genus=['Quercus','Betula','Olea'][idx]),s+7,side*8.6)
            if k%4:house(s,side*38,11,11,'residential')
        for s in range(391,length,61+idx*8):
            if (s//24)%3==0 or 965<s<1190:continue
            if rng.random()<.54:node(dict(natural='tree',genus=['Populus','Fagus','Olea'][idx]),s,side*rng.uniform(6.,12.))
        for s in (695,1396,1602):
            if side==-1 and s!=1396 or side==1 and s==1396:continue
            house(s,side*24,15,12,'farm')
            house(s+28,side*31,19,15,'barn')
            way(dict(highway='service',width='3.7'),[xy(s+12,0),xy(s+12,side*38)])
        if side==-1:
            way(dict(barrier='fence'),[xy(u,-5) for u in range(552,708,13)])
            way(dict(highway='residential'),[xy(192,0),xy(193,-18),xy(199,-68)])
    if idx==1:
        for side in (-1,1):
            for i in range(5):
                s=245+i*389+88*side
                way(dict(landuse='forest',leaf_type='needleleaved'),[(side*q,y) for q,y in [(96,s),(148,s-130),(226,s-155),(249,s+143),(161,s+125),(96,s)]])
    house(182 if idx!=1 else 208,-25,13,23,'church')
    for j,tags in enumerate([dict(amenity='bench'),dict(highway='bus_stop'),dict(amenity='post_box'),dict(amenity='bicycle_parking'),dict(leisure='picnic_table'),dict(bicycle_parking='stands',amenity='bicycle_parking')]):
        node(tags,71+41*j,(1 if j%2 else -1)*6.8)
    node(dict(place='village',name=name),180,-16);node(dict(highway='crossing'),174,0)
    sides=[]
    for d in range(75,360,40):
        v=dict(color=[[.69,.43,.32],[.81,.72,.60],[.89,.83,.72]][idx],built=.33,veg_high=.14,veg_low=.11)
        sides.append(dict(d=d,left=v,right=v,src='demo',image=d))
    route=out/'route';route.mkdir(parents=True,exist_ok=True)
    (route/'route.gpx').write_text(rt.to_gpx(),'utf-8')
    shelter=compute_shelter(rt,els);shelter['surface']=compute_surface(rt,els)
    (route/'shelter.json').write_text(json.dumps(shelter),'utf-8')
    (route/'meta.json').write_text(json.dumps(dict(name=name,length=float(rt.length),climb=int(np.maximum(0,np.diff(rt.ele)).sum()),region=style,description=desc,fictional=True)),'utf-8')
    with patch.object(landcover,'sample',return_value=None),patch.object(far,'RADIUS',4600.):
        st=build_world(rt,out/'world',dem=dem,elements=els,side_samples=sides,far_dem=dem,use_library=False)
    wp=out/'world/world.json';w=json.loads(wp.read_text())
    w['europa']['demo']=True;w['stats']['mapillary']=False;w['stats']['europa']['demo']=True
    wp.write_text(json.dumps(w,separators=(',',':')),'utf-8')
    kaart.build_map2d(out/'world')
    if shutil.which('node'):subprocess.run(['node',str(Path(__file__).parents[1]/'tools/compress.mjs'),str(out/'world')],check=True)
    print(name,rt.length,st['buildings'],st['europa']['variants'])
if __name__=='__main__':
    for name in sys.argv[1:] or PRESETS:build(name)
