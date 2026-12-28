"""Blender 5.2 | reversible, pixel-centered matching of a flat model sheet.
Use via runpy.run_path within Blender. No implicit file I/O on import.
Object coordinates are Blender XYZ. The camera looks down +Y with Z up.
"""
from pathlib import Path
from math import cos, pi, sin
from mathutils import Euler, Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view
import bpy
import numpy as np

class Sheet:
    def __init__(self, scene, path, pixel_size, *, label="Reference", pack=True, distance=None):
        path = Path(path).resolve(strict=True)
        if not (pixel_size > 0):
            raise ValueError("Provide a positive scale in Blender units per pixel")
        self.scene, self.unit = scene, float(pixel_size)
        self.image = bpy.data.images.load(str(path), check_existing=False)
        self.w, self.h = self.image.size[:]
        if min(self.w,self.h)<4:
            raise ValueError(f"Cannot decode reference {path}")
        if pack:
            self.image.pack()
        self.collection = bpy.data.collections.new(label)
        scene.collection.children.link(self.collection)
        size = max(self.w,self.h)*self.unit
        if distance is None:
            distance = 2.5*size
        if distance<=0:
            raise ValueError("Camera distance must be positive")
        data = bpy.data.cameras.new(label)
        data.type = 'ORTHO'
        data.sensor_fit = 'AUTO'
        data.ortho_scale = size
        data.clip_start, data.clip_end = distance*.001, max(distance*4, size*4)
        data.show_background_images = True
        bg = data.background_images.new()
        bg.image = self.image
        bg.frame_method, bg.display_depth, bg.alpha = 'FIT', 'BACK', 1.
        self.camera = bpy.data.objects.new(label, data)
        self.collection.objects.link(self.camera)
        self.camera.location = (0,-distance,0)
        self.camera.rotation_euler = (pi*.5,0,0)
        self.lock(self.camera)
        scene.camera = self.camera
        r = scene.render
        r.resolution_x,r.resolution_y = self.w,self.h
        r.resolution_percentage = 100
        r.pixel_aspect_x = r.pixel_aspect_y = 1
        r.use_border = False
        self.camera['Pixel pitch'] = self.unit
        self.camera['Image dimensions'] = [self.w,self.h]
        scene.view_layers[0].update()

    @staticmethod
    def lock(obj):
        obj.lock_location = obj.lock_rotation = obj.lock_scale = (True,)*3

    def pixel(self,x,y,depth=0.):
        """Zero-based top-left pixel center, depth in world units."""
        return Vector(((x+.5-self.w*.5)*self.unit, depth, (self.h*.5-y-.5)*self.unit))

    def project(self,co):
        ndc = world_to_camera_view(self.scene,self.camera,Vector(co))
        if not self.camera.data.clip_start < ndc.z < self.camera.data.clip_end:
            raise ValueError(f"Point outside depth range: {co}")
        return Vector((self.w*ndc.x-.5,self.h*(1.-ndc.y)-.5))

    def verify(self):
        """Catches a bad aspect, origin, shift or unintended camera transform."""
        self.scene.view_layers[0].update()
        error = max((self.project(self.pixel(x,y))-Vector((x,y))).length
                    for x in (0.,self.w*.5-.5,self.w-1.) for y in (0.,self.h*.5-.5,self.h-1.))
        if error>max(.01, max(self.w,self.h)*2.e-6):
            raise RuntimeError(f"Reference registration drift: {error:.4f}px")
        return error

    def matrix(self,xy, *, euler=(0.,0.,0.), scale=1., depth=0.):
        """XYZ Euler in radians. Scale is uniform across all three axes."""
        if scale<=0:
            raise ValueError("Scale must be positive")
        return (Matrix.Translation(self.pixel(*xy,depth)) @
                Euler(euler,'XYZ').to_matrix().to_4x4() @ Matrix.Scale(scale,4))

    def link_mesh(self,src,matrix, *, name, collection=None, color=(.06,.55,.72,1.)):
        """Static mesh only. Caller provides the full object-to-stage matrix.
        Reuses mesh data and all its shape keys. Copies no rig, modifiers or parents.
        For production rigs use an isolated study duplicate or evaluated snapshot.
        """
        if src.type!='MESH':
            raise TypeError("Expected a mesh")
        obj = bpy.data.objects.new(name,src.data)
        (self.collection if collection is None else collection).objects.link(obj)
        # Modern Blender stores vertex groups on the shared mesh as well.
        obj.matrix_world = matrix
        self.lock(obj)
        obj.color = color
        return obj

    def link_views(self, src, panels, *, screen=None, alpha=.25):
        """Place one unparented neutral mesh in registered panels on an isolated stage.

        Panels are (label, pixel center, XYZ degrees, uniform scale). Links share the
        source data only. Hide the original in the current view layer and in renders.
        The round trip checks camera geometry, never artwork agreement.
        """
        if src.type != "MESH" or src.parent is not None:
            raise ValueError("Use an unparented neutral study mesh")
        matrices = [(name, self.matrix(center, euler=np.radians(angles), scale=scale))
                    for name, center, angles, scale in panels]
        if not matrices:
            raise ValueError("Supply at least one registered view")
        result = [self.link_mesh(src, matrix, name=name) for name, matrix in matrices]
        src.hide_set(True)
        src.hide_render = True
        if screen is not None:
            self.set_view(screen, alpha=alpha)
        self.verify()
        return result

    def set_view(self,screen,alpha=.28,zoom=12.):
        """Call on a review screen only. Does not change other workspaces."""
        if not 0<=alpha<=1:
            raise ValueError("Alpha outside [0,1]")
        for area in screen.areas:
            if area.type!='VIEW_3D':
                continue
            s=area.spaces.active
            s.use_local_camera=True
            s.camera=self.camera
            s.lock_camera=False
            s.shading.type='SOLID'
            s.shading.light='FLAT'
            s.shading.color_type='OBJECT'
            s.shading.show_xray=True
            s.shading.xray_alpha=alpha
            s.shading.show_object_outline=False
            s.overlay.show_floor=False
            s.overlay.show_ortho_grid=False
            s.overlay.show_axis_x=False
            s.overlay.show_axis_y=False
            s.overlay.show_cursor=False
            s.overlay.show_outline_selected=False
            s.region_3d.view_perspective='CAMERA'
            s.region_3d.view_camera_offset=(0.,0.)
            s.region_3d.view_camera_zoom=zoom

    def guides(self, box, *, step=10, paths=(), zoom=None):
        """Add separate grid and trace collections in original, top-left pixel coordinates.

        The box excludes its right and bottom edges. Each open path covers one visible
        interval. A one-point path marks a landmark. Optional integer zoom sets a
        cropped render of the box in the study scene. No source pixels are changed.
        """
        x0, y0, x1, y1 = box
        if (not all(type(v) is int for v in (*box, step)) or step < 1 or
                not (0 <= x0 < x1 <= self.w and 0 <= y0 < y1 <= self.h)):
            raise ValueError("Use an integer box inside the sheet and a positive pixel step")
        paths = [list(path) for path in paths]
        if any(not path or any(not (x0 <= x < x1 and y0 <= y < y1) for x, y in path)
               for path in paths):
            raise ValueError("Supply nonempty visible paths with points inside the box")
        self.verify()
        if zoom is not None:
            r = self.scene.render
            max_percent = r.bl_rna.properties['resolution_percentage'].hard_max
            if type(zoom) is not int or zoom < 1 or zoom * 100 > max_percent:
                raise ValueError("Use a positive integer zoom within Blender's resolution limit")
            if self.scene.camera != self.camera or (r.resolution_x, r.resolution_y) != (self.w, self.h):
                raise ValueError("Use the sheet camera and native image dimensions")
            def border(edge, length):
                # Blender truncates float32 borders to output pixels. A rounded-down
                # fraction can shift the crop by a pixel, even at integer zoom.
                exact = edge / length
                value = np.float32(exact)
                if float(value) < exact:
                    value = np.nextafter(value, np.float32(1))
                return float(value)

            # Render borders use bottom-left pixel edges. Keep the camera and original pitch.
            r.resolution_percentage = 100 * zoom
            r.use_border = r.use_crop_to_border = True
            r.border_min_x, r.border_max_x = border(x0, self.w), border(x1, self.w)
            r.border_min_y = border(self.h - y1, self.h)
            r.border_max_y = border(self.h - y0, self.h)

        def group(name):
            collection = bpy.data.collections.new(name)
            self.collection.children.link(collection)
            return collection

        def ink(name, color):
            mat = bpy.data.materials.new(name)
            mat.diffuse_color = (*color, 1)
            mat.use_nodes = True
            tree = mat.node_tree
            tree.nodes.clear()
            emit = tree.nodes.new('ShaderNodeEmission')
            emit.inputs['Color'].default_value = mat.diffuse_color
            output = tree.nodes.new('ShaderNodeOutputMaterial')
            tree.links.new(emit.outputs[0], output.inputs['Surface'])
            return mat

        def link(group, data, mat):
            obj = bpy.data.objects.new(data.name, data)
            group.objects.link(obj)
            data.materials.append(mat)
            obj.color = mat.diffuse_color
            self.lock(obj)
            return obj

        def pen(group, name, mat, radius, depth):
            curve = bpy.data.curves.new(name, 'CURVE')
            curve.dimensions = '3D'
            curve.bevel_depth = self.unit * radius
            curve.bevel_resolution = 0
            link(group, curve, mat)

            def stroke(points):
                line = curve.splines.new('POLY')
                line.points.add(len(points) - 1)
                for point, (x, y) in zip(line.points, points):
                    point.co = (*self.pixel(x, y, depth), 1.)
            return stroke

        grid, trace = group("Pixel grid"), group("Landmarks")
        front = self.camera.location.y
        rule = pen(grid, "Grid", ink("Grid", (.05, .42, .68)), step * .012, front * .7)
        tab = pen(grid, "Labels", ink("Backing", (.01, .02, .04)), step * .32, front * .72)
        white = ink("Coordinates", (1., 1., 1.))

        def label(value, x, y):
            font = bpy.data.curves.new(str(value), 'FONT')
            font.body = str(value)
            font.size = self.unit * step * .46
            font.align_x = font.align_y = 'CENTER'
            obj = link(grid, font, white)
            obj.rotation_euler.x = pi / 2
            obj.location = self.pixel(x, y, front * .74)
            half = step * (.16 * len(font.body) + .12)
            tab([(x - half, y), (x + half, y)])

        for i, x in enumerate(range(x0, x1, step)):
            rule([(x, y0), (x, y1 - 1)])
            if i and i % 2 == 0 and x + step <= x1:
                label(x, x, y0 + step * .5)
        for i, y in enumerate(range(y0, y1, step)):
            rule([(x0, y), (x1 - 1, y)])
            if i and i % 2 == 0 and y + step <= y1:
                label(y, x0 + step, y)

        mark = pen(trace, "Visible intervals", ink("Trace", (1., .025, .14)), step * .023, front * .8)
        for path in paths:
            if len(path) > 1:
                mark(path)
            for x, y in path:
                mark([(x + step * .14 * cos(i * pi / 8), y + step * .14 * sin(i * pi / 8))
                      for i in range(17)])
        return grid, trace

    def comparison(self, objects=None, *, depth=None, tint=(.01, .45, .85), opacity=(.07, .72)):
        """Prepare a rendered, front-surface-only overlay in this study scene.

        Omit objects for the reference backdrop alone, e.g. when reading a grid.
        Use objects made by link_mesh, in an isolated scene. Copies their mesh
        data before assigning the diagnostic material. Original materials are
        untouched. Rerun on fresh linked objects to see later source edits.
        """
        backdrop_only = objects is None
        objects = [] if backdrop_only else list(objects)
        if (not backdrop_only and not objects) or any(
                o.type != 'MESH' or o not in list(self.collection.objects) for o in objects):
            raise ValueError("Use mesh copies in the sheet's study collection")
        if not 0 <= opacity[0] <= opacity[1] <= 1:
            raise ValueError("Use facing and grazing opacities in [0, 1]")
        if self.scene.camera != self.camera:
            raise ValueError("Make the sheet camera active")
        self.verify()
        if depth is None:
            depth = -self.camera.location.y
        self.project((0, depth, 0))

        def layer(name, shading):
            mat = bpy.data.materials.new(name)
            mat.use_nodes = True
            nodes = mat.node_tree.nodes
            link = mat.node_tree.links.new
            nodes.clear()
            def node(kind, x, y):
                n = nodes.new('ShaderNode' + kind)
                n.location = (x, y)
                return n
            tex = node('TexImage', -530, 300)
            tex.image = self.image
            tex.extension = 'EXTEND'
            coords = node('TexCoord', -780, 300)
            link(coords.outputs['Window'], tex.inputs['Vector'])
            color = tex.outputs['Color']
            if shading:
                geom = node('NewGeometry', -780, -90)
                dot = node('VectorMath', -540, -70)
                dot.operation = 'DOT_PRODUCT'
                link(geom.outputs['Normal'], dot.inputs[0])
                link(geom.outputs['Incoming'], dot.inputs[1])
                amount = node('MapRange', -310, -70)
                link(dot.outputs['Value'], amount.inputs[0])
                amount.inputs[3].default_value = opacity[1]
                amount.inputs[4].default_value = opacity[0]
                blend = node('MixRGB', -55, 200)
                link(amount.outputs[0], blend.inputs[0])
                link(color, blend.inputs[1])
                blend.inputs[2].default_value = (*tint, 1)
                color = blend.outputs[0]
            light = node('Emission', 170, 200)
            link(color, light.inputs['Color'])
            link(light.outputs[0], node('OutputMaterial', 400, 200).inputs['Surface'])
            return mat

        backdrop = bpy.data.meshes.new("Reference plane")
        corners = [(-1,-1), (1,-1), (1,1), (-1,1)]
        backdrop.from_pydata([(x*self.w*self.unit, depth, z*self.h*self.unit)
                              for x, z in corners], [], [(0,1,2,3)])
        plane = bpy.data.objects.new("Reference plane", backdrop)
        self.collection.objects.link(plane)
        backdrop.materials.append(layer("Registered image", False))
        if backdrop_only:
            return plane
        surface = layer("Registered surface", True)
        for obj in objects:
            obj.data = obj.data.copy()
            obj.data.materials.clear()
            obj.data.materials.append(surface)
            obj.material_slots[0].link = 'DATA'
            obj.data.polygons.foreach_set('material_index', [0]*len(obj.data.polygons))
        return plane
