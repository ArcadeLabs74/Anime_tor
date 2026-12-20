"""Cascadeur service script. Transfers nine root samples in a temporary scene."""
sm=app.get_scene_manager()
original=sm.current_scene()
tmp=sm.create_application_scene()
sm.set_current_scene(tmp)
try:
    sc=tmp.domain_scene()
    p=pycsc.wrap(sc)
    def add(ps):
        ps.create_object('Motion sample')
    p.edit('Create sample',add)
    obj=list(p.get_scene_objects(names=['Motion sample']))[0]
    layer=sc.layers_viewer().layer_id_by_obj_id(obj.handle)
    def key(model, update, updater, session):
        ed=model.layers_editor()
        ed.set_section(csc.layers.layer.Section(), 28, layer)
        model.fit_animation_size_by_layers()
        for f in (*range(9),12,20,28):
            ed.set_fixed_interpolation_or_key_if_need(layer,f,True)
            def linear(section):
                section.interval.interpolation=csc.layers.layer.Interpolation.LINEAR
            ed.change_section(f,layer,linear)
    sc.modify_update_with_session('Prepare sample frames',key)
    
    xyz=[[-0.85415, 0.0, 263.20114], [-0.0819, 0.0, 266.52074], [0.94622, 0.0, 269.39662], [1.8882, 0.0, 272.6645], [3.1784, 0.0, 277.33154], [4.1015, 0.0, 283.41963], [4.66421, 0.0, 290.85126], [4.93377, 0.0, 299.9367], [5.0439, 0.0, 309.33242]]
    def positions(ps):
        for f,pt in enumerate(xyz):
            obj.Transform.global_position.set(np.asarray(pt),frames=f)
            ps.su.run_update(None,f)
    p.edit('Blend sample',positions)
    def read(start):
        return [list(map(float,obj.Transform.global_position.get(start+i))) for i in range(9)]
    p.select([obj])
    layers=app.get_tools_manager().get_tool('AnimationWithLayersCopier')
    sc.set_current_frame(0)
    p.select_frame_range((0,8))
    layers.copy_interval(tmp)
    sc.set_current_frame(12)
    p.select_frame_range((12,20))
    layers.paste_interval(tmp)
    result={'input_cm':xyz,'source_cm':read(0),'dest_cm':read(12),'max_error_cm':float(np.max(np.abs(np.asarray(xyz)-np.asarray(read(12)))))}
finally:
    sm.set_current_scene(original)
    sm.remove_application_scene(tmp)
