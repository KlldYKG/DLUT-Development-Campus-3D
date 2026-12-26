import math
from kb_common import ribbon, box_between

def _stair_path(mb, mats, zm, pts, zoff,width):
    # R7: height-driven proxy only. The source has no measured tread counts.
    for a,b in zip(pts,pts[1:]):
        length=math.dist(a,b)
        if length<0.01:
            continue
        ux,uy=(b[0]-a[0])/length,(b[1]-a[1])/length
        def point(t,side=0):
            x,y=a[0]+ux*t-uy*side,a[1]+uy*t+ux*side
            return x,y,zm(x,y)+zoff
        count=math.ceil(length/3.0)
        for j in range(count):
            lo,hi=length*j/count,length*(j+1)/count
            za,zb=point(lo)[2],point(hi)[2]
            if abs(zb-za)<0.26:
                v,f=ribbon([point(lo)[:2],point(hi)[:2]],width,z_fn=zm,z_off=zoff)
                mb.add(v,f,mats["granite"])
            else:
                steps=math.ceil(abs(za-zb)/0.155)
                run=(hi-lo)/steps
                for k in range(steps):
                    x,y,_=point(lo+(k+0.5)*run)
                    top=za+(zb-za)*(k+(zb>za))/steps
                    mb.box(x,y,top-0.55,run,width,0.55,mats["granite_light"],rot_z=math.atan2(uy,ux))
            for side in (-width/2+0.05,width/2-0.05):
                p,q=point(lo,side),point(hi,side)
                box_between(mb,(*p[:2],za+0.93),(*q[:2],zb+0.93),0.055,0.055,mats["metal_railing"])
                for v,h in [(p,za),(q,zb)]:
                    mb.box(*v[:2],h-0.12,0.055,0.055,1.05,mats["metal_railing"])
