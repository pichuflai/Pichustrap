import unittest
from unittest.mock import patch
from types import SimpleNamespace
from s4mi_fflags.services import vsync

class VSyncTests(unittest.TestCase):
    def test_disable_sets_only_sober_scoped_user_overrides(self):
        calls=[]
        def runner(args, **kwargs):
            calls.append(args)
            return SimpleNamespace(returncode=0, stdout='', stderr='')
        with patch.object(vsync.shutil, 'which', return_value='/usr/bin/flatpak'):
            msg=vsync.disable_sober_vsync(runner=runner)
        self.assertEqual(calls[0], ['/usr/bin/flatpak','info',vsync.APP_ID])
        self.assertEqual(calls[1], ['/usr/bin/flatpak','override','--user','--env=vblank_mode=0','--env=MESA_VK_WSI_PRESENT_MODE=immediate',vsync.APP_ID])
        self.assertIn('únicamente a Sober', msg)

    def test_restore_unsets_only_managed_variables(self):
        calls=[]
        def runner(args, **kwargs):
            calls.append(args)
            return SimpleNamespace(returncode=0, stdout='', stderr='')
        with patch.object(vsync.shutil, 'which', return_value='/usr/bin/flatpak'):
            vsync.restore_sober_vsync(runner=runner)
        self.assertEqual(calls, [['/usr/bin/flatpak','override','--user','--unset-env=vblank_mode','--unset-env=MESA_VK_WSI_PRESENT_MODE',vsync.APP_ID]])

    def test_missing_sober_does_not_apply_override(self):
        calls=[]
        def runner(args, **kwargs):
            calls.append(args)
            return SimpleNamespace(returncode=1, stdout='', stderr='missing')
        with patch.object(vsync.shutil, 'which', return_value='/usr/bin/flatpak'):
            with self.assertRaisesRegex(RuntimeError, 'No se encontró Sober'):
                vsync.disable_sober_vsync(runner=runner)
        self.assertEqual(len(calls), 1)

if __name__ == '__main__': unittest.main()
