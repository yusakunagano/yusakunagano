# quick clay render of meshes with Cycles
import bpy,numpy as np,math,sys
def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def add(name,v,f,col=(.7,.5,.4),smooth=True):
    m=bpy.data.meshes.new(name);m.from_pydata([(x,-z*1.0,y) for x,y,z in v],[],f);m.update()
    o=bpy.data.objects.new(name,m);bpy.context.scene.collection.objects.link(o)
    if smooth:
        for p in m.polygons:p.use_smooth=True
    mt=bpy.data.materials.new(name);mt.use_nodes=True;b=mt.node_tree.nodes['Principled BSDF'];b.inputs['Base Color'].default_value=(*col,1);b.inputs['Roughness'].default_value=.6
    m.materials.append(mt);return o
def shot(out,az=20,el=5,target=(0,0,.95),dist=3.2,res=(500,800),fov=36,n=16):
    s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.samples=n;s.cycles.use_denoising=False;s.render.resolution_x,s.render.resolution_y=res
    if not s.world:s.world=bpy.data.worlds.new('w')
    s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.5,.55,.62,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=.5
    if 'key' not in bpy.data.objects:
        l=bpy.data.lights.new('key','SUN');l.energy=3.;l.angle=.05;o=bpy.data.objects.new('key',l);o.rotation_euler=(math.radians(50),0,math.radians(35));s.collection.objects.link(o)
    a,e=math.radians(az),math.radians(el)
    # player faces -z in game = +y in blender here
    c=bpy.data.cameras.new('c');co=bpy.data.objects.new('c',c);s.collection.objects.link(co);c.angle=math.radians(fov)
    from mathutils import Vector
    t=Vector(target);p=t+Vector((math.sin(a)*math.cos(e),math.cos(a)*math.cos(e),math.sin(e)))*dist
    co.location=p;co.rotation_euler=(t-p).to_track_quat('-Z','Y').to_euler();s.camera=co
    bpy.data.objects['key'].rotation_euler=(math.radians(48),0,math.radians(180-az-35))
    s.render.filepath=out;bpy.ops.render.render(write_still=True)
