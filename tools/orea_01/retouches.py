import unreal as u
import traceback, pathlib, time
def live_session():
 folder=pathlib.Path(__file__).resolve().parent
 tick_start=time.monotonic()
 last=[0]
 def note(message):
  with (folder/'retouches.log').open('a',encoding='utf8') as f:f.write(time.strftime('%H:%M:%S ')+message+'\n')
  u.log('Oréa : '+message)
 todo=['R2_'+str(i) for i in range(1,36)]
 def update(dt):
  now=time.monotonic()
  if now-last[0]<1.5:return
  last[0]=now
  if now-tick_start>3600 or (folder/'fin_r2.ok').exists():
   u.unregister_slate_post_tick_callback(handle);note('Session terminée');return
  if now-tick_start<5:return
  if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():return
  world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
  if not world or world.get_name()!='L_Quai':return
  for stage in todo[:]:
   script=folder/(stage+'.py')
   if not script.exists() or not (folder/(stage+'.ok')).exists():continue
   todo.remove(stage)
   note('Début '+stage)
   try:
    code=script.read_text(encoding='utf-8-sig')
    exec(compile(code,str(script),'exec'),{'__file__':str(script),'__name__':'__main__'})
    note('Fin '+stage)
   except Exception:note(traceback.format_exc())
   break
 handle=u.register_slate_post_tick_callback(update)
 note('Vue de travail prête')
live_session()