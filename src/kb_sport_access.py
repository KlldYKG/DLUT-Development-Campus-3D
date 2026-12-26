"""Grounded entrances and circulation for the Development Zone sports facilities."""
import math
from kb_common import box_between


def stair_flight(mesh,mats,centre,axis,start,end,width,lower,upper,terrain):
    """A level tread sequence along the unit axis, with solid stone risers."""
    count=max(1,math.ceil(abs(upper-lower)/.155))
    run=(end-start)/count
    angle=math.atan2(axis[1],axis[0])
    for i in range(count):
        s=start+(i+.5)*run
        x,y=(a+s*b for a,b in zip(centre,axis))
        height=lower+(upper-lower)*(i+1)/count
        bottom=min(height-.22,terrain(x,y)-.14)
        mesh.box(x,y,bottom,run+.006,width,height-bottom,mats["granite_light"],rot_z=angle)
    return count


def sports_landing(mesh,mats,centre,axis,start,end,width,z,terrain):
    s=(start+end)/2
    x,y=(a+s*b for a,b in zip(centre,axis))
    bottom=min(z-.19,terrain(x,y)-.16)
    mesh.box(x,y,bottom,end-start+.006,width,z-bottom,mats["granite_light"],
             rot_z=math.atan2(axis[1],axis[0]))


def stair_rail(mesh,mats,points):
    for a,b in zip(points,points[1:]):
        box_between(mesh,(a[0],a[1],a[2]+.92),(b[0],b[1],b[2]+.92),
                    .045,.045,mats["metal_railing"])
    for x,y,z in points:
        mesh.box(x,y,z,.055,.055,.94,mats["metal_railing"])


def gym_entrances(mesh,mats,ground,x_east,centre_y,floor):
    # Draft in local facade coordinates, then rotate onto the modeled east wall.
    start_vertex=len(mesh.verts)
    cx,y0=0.0,0.0
    def terrain(x,y):
        return ground(x_east-y,centre_y+x)
    # Front apron grades into the entrance's lower stair. Tile joints run
    # across the apron outside the vehicle route.
    from kb_site import _densify,_strip_fill
    front=(cx,y0-18)
    front_to=7.0
    front_from=1.0
    lower=max(terrain(cx+i*4,y0-17) for i in range(-6,7))+.18
    middle=(lower+floor)/2
    strip=[(cx,y0-34),(cx,y0-19),(cx,y0-17)]
    def front_grade(x,y):
        t=max(0,min(1,(y-(y0-27))/10))
        return (terrain(x,y)+.11)*(1-t)+lower*t
    _strip_fill(mesh,_densify(strip,1.1),-25,25,24,front_grade,0,mats["plaza"])
    stair_flight(mesh,mats,front,(0,1),front_from,front_to,50,lower,middle,terrain)
    sports_landing(mesh,mats,front,(0,1),7,9,48,middle,terrain)
    for side in (-1,1):
        c=(cx+side*16,front[1])
        stair_flight(mesh,mats,c,(0,1),9,15.5,14,middle,floor,terrain)
        sports_landing(mesh,mats,c,(0,1),15.5,18.16,14,floor,terrain)
        stair_rail(mesh,mats,[(c[0]+side*6.65,front[1]+s,z) for s,z in
                             [(9,middle),(12.25,(middle+floor)/2),(15.5,floor)]])
    sports_landing(mesh,mats,front,(0,1),17,18.16,40,floor,terrain)
    mesh.box(cx,y0-6.55,middle,16.9,5.0,.65,mats["wall_terracotta"])
    mesh.box(cx,y0-6.55,middle+.065,16.2,4.5,.63,mats["lawn_dark"])

    for i in range(start_vertex,len(mesh.verts)):
        x,y,z=mesh.verts[i]
        mesh.verts[i]=(x_east-y,centre_y+x,z)


def grandstand(mesh,mats,terrain,cx,cy,track_z):
    """West seating faces the field, with a fully connected front concourse."""
    from kb_common import curved_roof_grid
    from kb_site import _densify,_strip_fill
    back,front=-401.0,-387.0
    west_track=cx-48
    front_z=track_z+.025
    rear_z=front_z+5.28
    rows=11
    width=104
    aisle_centres=(-39,-17,17,39)
    breaks=[(-52,-40.3),(-37.7,-18.3),(-15.7,15.7),(18.3,37.7),(40.3,52)]
    row_run=(front-back)/rows
    for i in range(rows):
        x=front-(i+.5)*row_run
        top=front_z+(i+1)*(rear_z-front_z)/rows
        for a,b in breaks:
            ctr=cy+(a+b)/2
            foot=min(terrain(x,ctr)-.2,front_z-.6)
            mesh.box(x,ctr,foot,row_run+.01,b-a,top-foot,mats["concrete"])
            mesh.box(x-.19,ctr,top+.014,.36,b-a-.18,.21,mats["seat_blue" if i%3!=1 else "seat_white"])
    for y in aisle_centres:
        c=(front,cy+y)
        stair_flight(mesh,mats,c,(-1,0),0,front-back,2.6,front_z,rear_z,terrain)
        stair_rail(mesh,mats,[(front-x,cy+y+1.14,front_z+(rear_z-front_z)*x/14) for x in (0,3.5,7,10.5,14)])
    sports_landing(mesh,mats,(0,cy),(1,0),back-2.6,back,width,rear_z,terrain)
    # Landings are outside the running lanes, with a zero-step meeting at x=-383.
    sports_landing(mesh,mats,(0,cy),(1,0),front,west_track,104,front_z,terrain)
    # Wrap each end into the existing terrain, clear of the curved running lanes.
    for side in (-1,1):
        edge=cy+side*52
        start=(front+1.4,edge)
        end=(front-3.6,edge+side*10)
        def approach(x,y):
            t=max(0,min(1,abs(y-edge)/10))
            return front_z*(1-t)+(terrain(x,y)+.13)*t
        _strip_fill(mesh,_densify([start,end],.8),-1.45,1.45,4,approach,0,mats["plaza"])
    roof_base=rear_z+3.15
    def canopy(x,y):
        return roof_base+1.35*(1-((x-back-6)/15)**2)-.38*((y-cy)/54)**2
    curved_roof_grid(mesh,back-2.7,front+2.1,cy-15,cy+15,16,14,
                     canopy,mats["roof_white"],mats["metallic_white"],.23,mats["steel_white"])
    for off in range(-12,13,6):
        x,y=back-1.5,cy+off
        g=terrain(x,y)-.18
        mesh.box(x,y,g,.34,.34,canopy(x,y)-g,mats["steel_white"])
        box_between(mesh,(x,y,canopy(x,y)-.45),(front+1.4,y,canopy(front+1.4,y)-.28),
                    .20,.31,mats["steel_white"])
    # Project the central officials' deck from rear rows rather than onto the track.
    mesh.box(-397.8,cy,rear_z-.57,5.5,19,.68,mats["wall_light"])
    mesh.box(-395.14,cy,rear_z+.11,.16,18.9,.88,mats["metal_railing"])

    # East terraced seating and a level aisle along the track straight.
    east_track=cx+48
    sports_landing(mesh,mats,(0,cy),(1,0),east_track,east_track+2.8,79,front_z,terrain)
    for a,b in [(-38,-21.3),(-19,19),(21.3,38)]:
        for row in range(6):
            x=east_track+3.35+row*1.1
            top=front_z+(row+1)*.43
            foot=min(front_z-.18,terrain(x,cy+(a+b)/2)-.20)
            mesh.box(x,cy+(a+b)/2,foot,1.105,b-a,top-foot,mats["concrete"])
    for off in (-20.15,20.15):
        c=(east_track+2.8,cy+off)
        stair_flight(mesh,mats,c,(1,0),0,6.6,2.3,front_z,front_z+2.58,terrain)
    # East rear walkway and a short link toward the adjacent arrival side.
    sports_landing(mesh,mats,(0,cy),(1,0),east_track+9.4,east_track+11.4,76,front_z+2.58,terrain)
    def east_grade(x,y):
        t=max(0,min(1,(x-east_track-11.2)/9))
        return (front_z+2.58)*(1-t)+(terrain(x,y)+.13)*t
    _strip_fill(mesh,_densify([(east_track+11.2,cy-20.15),(east_track+20.2,cy-20.15)],.6),
                -1.3,1.3,4,east_grade,0,mats["plaza"])
