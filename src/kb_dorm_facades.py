"""Facade and entry details for the Qiyuan residences."""
import math

# Door-facing sides in model coordinates, selected from the existing courtyard paths.
ENTRY_NORMAL = {
    "309375779":(0,-1), "309375778":(0,-1), "309375777":(1,0),
    "309375780":(0,1), "309375781":(0,1), "375541046":(0,1),
}
SEVEN_CENTRE=(381.7,-96.47)
SEVEN_TANGENT=(.96,-.280)
SEVEN_OUT=(-.280,-.96)


def seven_point(offset, across=0):
    return tuple(v+offset*n+across*t for v,n,t in zip(SEVEN_CENTRE,SEVEN_OUT,SEVEN_TANGENT))


def dorm_bays(mesh,mats,key,start,tangent,normal,length,base,storey,floors,count):
    ux,uy=tangent
    nx,ny=normal
    angle=math.atan2(uy,ux)
    hint=ENTRY_NORMAL.get(key)
    courtyard=hint is not None and ux*ux+uy*uy>.95 and nx*hint[0]+ny*hint[1]>.7 and length>13
    bay=length/count
    white="trim_white"
    for floor in range(floors):
        z=base+floor*storey
        low=z+(.68 if floor or hint is None else .72)
        high=z+storey-.48
        for i in range(count):
            x=start[0]+ux*(i+.5)*bay
            y=start[1]+uy*(i+.5)*bay
            enclosed=courtyard and floor>0 and key!="309375780"
            width=bay*(.73 if enclosed else .60)
            front=.33 if enclosed else .08
            mesh.box(x+nx*front,y+ny*front,low,width,.10,high-low,mats["glass"],rot_z=angle)
            for along in (-width/2,0,width/2):
                mesh.box(x+ux*along+nx*(front+.07),y+uy*along+ny*(front+.07),
                         low,.075,.09,high-low,mats[white],rot_z=angle)
            for level in (low,high-.07,low+(high-low)*.73):
                mesh.box(x+nx*(front+.08),y+ny*(front+.08),level,width,.09,.07,mats[white],rot_z=angle)
            if enclosed:
                mesh.box(x+nx*.22,y+ny*.22,z+.1,width,.50,.57,mats["wall_panel"],rot_z=angle)
                for along in (-width/2,width/2):
                    mesh.box(x+ux*along+nx*.17,y+uy*along+ny*.17,z+.1,.095,.38,high-z-.1,
                             mats[white],rot_z=angle)


def seven_entry(mesh,mats,terrain,base):
    """Join the angled podium door to the existing stair path surface."""
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from kb_facades import glazed_entry
    road=bpy.data.objects["道路与步道"]
    coords=[road.matrix_world@v.co for v in road.data.vertices]
    path=BVHTree.FromPolygons(coords,[tuple(p.vertices) for p in road.data.polygons if p.normal.z>.65])
    t=SEVEN_TANGENT
    n=SEVEN_OUT
    angle=math.atan2(t[1],t[0])
    door=seven_point(.12)
    # Account for the uphill approach when setting the lower landing.
    threshold=max(base+.30,terrain.h(*door)+.38,
                  max(terrain.h(*seven_point(offset))+.13 for offset in (0.6,1.2,1.8,2.1)))
    end=13.24  # stop just inside the near edge of the 2.4 m walk
    x,y=seven_point(end)
    hit,*_=path.ray_cast(Vector((x,y,150)),Vector((0,0,-1)),150)
    if hit is None:
        raise ValueError("Seven entrance no longer meets existing paved path")
    top=hit.z
    rise=top-threshold
    # Step risers follow the terrain-driven rise from the podium door to the path.
    count=max(1,math.ceil(abs(rise)/.155))
    start=2.1
    stop=end-1.25
    span=(stop-start)/count

    def platform(lo,hi,height,width):
        x,y=seven_point((lo+hi)/2)
        bottom=min(height-.18,terrain.h(x,y)-.25)
        mesh.box(x,y,bottom,width,hi-lo,height-bottom,mats["granite_light"],rot_z=angle)

    platform(.0,start,threshold,4.6)
    for i in range(count):
        platform(start+i*span,start+(i+1)*span,threshold+rise*(i+1)/count,3.1)
    platform(stop,end,top,3.1)
    glazed_entry(mesh,mats,door,t,n,threshold,5.6,2.6,.12)
    x,y=seven_point(1.3)
    mesh.box(x,y,threshold+3,7.0,2.9,.28,mats["frame_white"],rot_z=angle)
    for side in (-3.15,3.15):
        x,y=seven_point(2.1,side)
        ground=terrain.h(x,y)
        mesh.box(x,y,ground,.32,.32,threshold+3-ground,mats["wall_panel"],rot_z=angle)
    from kb_common import box_between
    for side in (-1.45,1.45):
        a=seven_point(start,side)
        b=seven_point(stop,side)
        box_between(mesh,(*a,threshold+.93),(*b,top+.93),.05,.05,mats["metal_railing"])
        for i in range(5):
            f=i/4
            x,y=seven_point(start+f*(stop-start),side)
            mesh.box(x,y,threshold+f*rise,.055,.055,.94,mats["metal_railing"])
    return threshold,top,count,end
