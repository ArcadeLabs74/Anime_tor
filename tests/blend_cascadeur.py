"""Run inside Cascadeur's script service. Uses a scratch scene and the native copy buffers."""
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
        for f in (0,4,8,12,20,28):
            ed.set_fixed_interpolation_or_key_if_need(layer,f,True)
            def linear(section):
                section.interval.interpolation=csc.layers.layer.Interpolation.LINEAR
            ed.change_section(f,layer,linear)
    sc.modify_update_with_session('Prepare sample frames',key)
    def positions(ps):
        for f,x in [(0,0),(4,40),(8,80),(12,-10),(20,-20),(28,-30)]:
            obj.Transform.global_position.set(np.array([x,0.,0.]),frames=f)
            ps.su.run_update(None,f)
    p.edit('Set motion',positions)
    def read():
        return [round(float(obj.Transform.global_position.get(i)[0]),4) for i in range(29)]
    out={'before':read()}
    p.select([obj])
    p.select_frame_range((0,8))
    out['selected']=len(p.get_selection())
    result=out
    copier=app.get_tools_manager().get_tool('AnimationDataCopier')
    sc.set_current_frame(4)
    p.select_frame_range((0,8))
    copier.copy(tmp)
    sc.set_current_frame(12)
    p.select_frame_range((12,20))
    copier.paste_into_interval(tmp)
    out['from_frame_4']=read()
    layers=app.get_tools_manager().get_tool('AnimationWithLayersCopier')
    sc.set_current_frame(0)
    p.select_frame_range((0,8))
    layers.copy_interval(tmp)
    sc.set_current_frame(12)
    p.select_frame_range((12,20))
    layers.paste_interval(tmp)
    out['layers']=read()
    result=out
finally:
    sm.set_current_scene(original)
    sm.remove_application_scene(tmp)
