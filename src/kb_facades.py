"""Facade details for the five R9 buildings, defined in wall-local coordinates."""
import math


def glazed_entry(mesh,mats,centre,direction,normal,z,width,height,offset):
    ux,uy=direction
    nx,ny=normal
    angle=math.atan2(uy,ux)

    def piece(along,depth,base,w,d,h,material):
        mesh.box(centre[0]+ux*along+nx*(offset+depth),
                 centre[1]+uy*along+ny*(offset+depth),base,w,d,h,
                 mats[material],rot_z=angle)

    piece(0,0,z+.04,width,.07,height,"glass_dark")
    for i in range(5):
        piece(width*(i/4-.5),.08,z+.04,.075,.10,height,"metallic_white")
    for level in (.06,height*.76,height):
        piece(0,.08,z+level,width,.10,.085,"metallic_white")
    for along in (-width*.08,width*.08):
        piece(along,.18,z+.92,.044,.075,.34,"metallic_white")


def teaching_windows(mesh,mats,key,start,end,tangent,normal,length,z,storey,floors,curved_end):
    ux,uy=tangent
    nx,ny=normal
    angle=math.atan2(uy,ux)
    is_arc=key=="357023723"
    pitch=5.5 if is_arc else (3.1 if curved_end else 3.45)
    count=max(1,round(length/pitch))
    bay=length/count

    def piece(along,depth,base,w,d,h,material):
        mesh.box(start[0]+ux*along+nx*depth,start[1]+uy*along+ny*depth,
                 base,w,d,h,mats[material],rot_z=angle)

    for floor in range(floors):
        base=z+storey*floor
        sill=base+(.55 if is_arc else .88)
        head=base+storey-.72
        for index in range(count):
            centre=(index+.5)*bay
            width=bay*(.83 if is_arc or curved_end else .72)
            piece(centre,.075,sill,width,.085,head-sill,"glass_ribbon")
            for dx in (-width/2,0,width/2):
                piece(centre+dx,.135,sill,.075,.075,head-sill,"metallic_white")
            for level in (sill,head-.07,sill+(head-sill)*.72):
                piece(centre,.14,level,width,.08,.07,"metallic_white")
            piece(centre,.19,sill-.13,width+.08,.23,.105,"trim_white")
        if curved_end:
            piece(length/2,.23,base+storey-.36,max(.2,length-.04),.39,.29,"frame_white")
    if is_arc:
        for index in range(count):
            piece((index+.08)*bay,.22,z,.28,.45,floors*storey-.19,"trim_white")
