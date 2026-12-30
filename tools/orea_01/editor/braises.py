"""Oréa • conversion du foyer translucide en variante masquée pour les maisons Nanite."""
import unreal as u

SOURCE = '/Game/Orea/Mat/M_BraiseVivante'
TARGET = '/Game/Orea/Mat/M_BraiseNanite'


def build():
    if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():
        raise RuntimeError('Terminer la partie avant la conversion')
    lib, edit, mp = u.EditorAssetLibrary, u.MaterialEditingLibrary, u.MaterialProperty
    if not lib.does_asset_exist(SOURCE):
        raise RuntimeError('Matériau original du foyer absent')
    if lib.does_asset_exist(TARGET):
        m = lib.load_asset(TARGET)
    else:
        m = lib.duplicate_asset(SOURCE, TARGET)
    if not isinstance(m, u.Material):
        raise RuntimeError('Copie du foyer impossible')
    if m.get_editor_property('blend_mode') == u.BlendMode.BLEND_TRANSLUCENT:
        alpha = edit.get_material_property_input_node(m, mp.MP_OPACITY)
        if not alpha:
            raise RuntimeError('Animation de l’opacité absente')
        m.modify()
        m.set_editor_property('blend_mode', u.BlendMode.BLEND_MASKED)
        m.set_editor_property('opacity_mask_clip_value', .30)
        if not edit.connect_material_property(alpha, '', mp.MP_OPACITY_MASK):
            raise RuntimeError('Raccord du masque impossible')
    if m.get_editor_property('blend_mode') != u.BlendMode.BLEND_MASKED:
        raise RuntimeError('Mode de fusion inattendu')
    for pin in (mp.MP_OPACITY_MASK, mp.MP_EMISSIVE_COLOR, mp.MP_WORLD_POSITION_OFFSET):
        if not edit.get_material_property_input_node(m, pin):
            raise RuntimeError('Entrée absente du foyer • ' + str(pin))
    edit.set_material_usage(m, u.MaterialUsage.MATUSAGE_NANITE)
    edit.recompile_material(m)
    if not lib.save_loaded_asset(m, False):
        raise RuntimeError('Enregistrement impossible')
    return m


if __name__ == '__main__':
    build()
