from datetime import date, datetime, timezone
import unittest
from unittest.mock import patch
import campus_features as campus

class CampusFeatureTests(unittest.TestCase):
    def setUp(self):
        from tempfile import TemporaryDirectory
        import os
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(os.environ, {'XDG_DATA_HOME': directory.name, 'XDG_CONFIG_HOME': directory.name})
        env.start()
        self.addCleanup(env.stop)

    def test_profile_allowlist(self):
        result = campus.sanitize_profile({'login':'student','email':'private@example.test',
            'wallet':10,'projects_users':[{'project':{'name':'Libft'},'validated?':True}]}, 'student')
        self.assertNotIn('email', result)
        self.assertTrue(result['projects'][0]['validated'])
        self.assertEqual(result['wallet'], 10)

    def test_wrong_login(self):
        with self.assertRaises(campus.APIError):
            campus.sanitize_profile({'login':'other'}, 'student')

    def test_missing_token(self):
        with patch.object(campus,'current_login',return_value='student'), patch.object(campus,'token',return_value=None):
            result=campus.profile_data()
        self.assertEqual(result['login'],'student')
        self.assertIsNone(result['profile'])

    def test_clip(self):
        day=date(2026,11,24)
        start,_=campus.day_bounds(day)
        rows=[{'begin_at':'2026-11-23T20:00:00Z','end_at':'2026-11-24T03:00:00Z'},
              {'begin_at':'bad','end_at':None},{'begin_at':'2026-11-24T08:00:00Z','end_at':None}]
        now=datetime(2026,11,24,9,tzinfo=timezone.utc)
        result=campus.clip_sessions(rows,day,now)
        self.assertEqual(len(result),2)
        self.assertEqual(result[0]['start'],start.isoformat())
        self.assertTrue(result[1]['ongoing'])

    def test_project_registrations_include_ungraded_and_paginate(self):
        rows=[{'id':i,'project':{'name':f'Project {i}'},'status':'finished','validated?':True,'final_mark':100} for i in range(100)]
        active={'id':100,'project':{'name':'Current project'},'status':'in_progress','validated?':None,'final_mark':None}
        with patch.object(campus,'api_get',side_effect=[rows,[active]]) as get:
            projects,complete=campus.fetch_projects('student','token')
        self.assertTrue(complete)
        self.assertEqual(len(projects),101)
        self.assertEqual(projects[-1]['status'],'in_progress')
        self.assertIsNone(projects[-1]['mark'])
        self.assertIsNone(projects[-1]['validated'])
        self.assertEqual(get.call_args.args[0],'users/student/projects_users')
        self.assertEqual(get.call_args.args[2]['page[number]'],2)

    def test_profile_uses_registered_projects_not_embedded_subset(self):
        raw={'login':'student','projects_users':[]}
        active={'name':'Current','status':'in_progress','validated':None,'mark':None}
        with patch.object(campus,'current_login',return_value='student'), patch.object(campus,'token',return_value='token'), patch.object(campus,'api_get',return_value=raw), patch.object(campus,'fetch_projects',return_value=([active],True)):
            result=campus.profile_data()
        self.assertEqual(result['profile']['projects'],[active])

    def test_catalog_session_status(self):
        now = datetime(2026, 11, 24, 12, tzinfo=timezone.utc)
        session = {'campus_id': 1, 'cursus_id': 21, 'is_subscriptable': True,
                   'begin_at': None, 'end_at': None}
        self.assertEqual(campus.project_availability({'project_sessions':[session]},21,[1],now),'unknown')
        self.assertEqual(campus.project_availability({'project_sessions':[session]},21,[2],now),'unknown')
        self.assertEqual(campus.project_availability({},21,[1],now),'unknown')
        self.assertEqual(campus.project_availability({'project_sessions':[dict(session,is_subscriptable=False)]},21,[1],now),'closed')
        self.assertEqual(campus.project_availability({'project_sessions':[dict(session,begin_at='2027-01-01T00:00:00Z')]},21,[1],now),'closed')

    def test_avatar_candidates_and_long_url(self):
        medium = 'https://cdn.intra.42.fr/users/medium_student.jpg?' + 'x'*300
        original = 'https://cdn.intra.42.fr/users/student.jpg'
        raw = {'login':'student', 'image':{'link':original,'versions':{'medium':medium}}}
        self.assertEqual(campus.sanitize_profile(raw,'student')['avatar'],medium)
        self.assertEqual(campus.avatar_candidates(raw),[medium,original])
        for invalid in ('http://cdn.intra.42.fr/image.jpg',
                        'https://cdn.intra.42.fr.evil.test/image.jpg',
                        'https://cdn.intra.42.fr:444/image.jpg',
                        'https://user:secret@cdn.intra.42.fr/image.jpg',
                        'https://127.0.0.1/image.jpg'):
            self.assertFalse(campus.allowed_avatar_url(invalid))

    def test_avatar_is_bound_to_active_login(self):
        with patch.object(campus,'current_login',return_value='student'), patch.object(campus,'api_get') as get:
            with self.assertRaises(campus.APIError):
                campus.avatar_data('another')
        get.assert_not_called()

    def test_avatar_fallback_and_cache(self):
        medium = 'https://cdn.intra.42.fr/medium.jpg'
        original = 'https://cdn.intra.42.fr/original.jpg'
        raw = {'login':'student','image':{'link':original,'versions':{'medium':medium}}}
        image = ('image/jpeg',b'\xff\xd8\xfftest')
        with patch.object(campus,'_AVATAR_CACHE',None), patch.object(campus,'current_login',return_value='student'), patch.object(campus,'token',return_value='test-token'), patch.object(campus,'api_get',return_value=raw) as get, patch.object(campus,'download_avatar',side_effect=[campus.APIError('missing'),image]) as download:
            self.assertEqual(campus.avatar_data('student'),image)
            self.assertEqual(campus.avatar_data('student'),image)
            self.assertEqual(download.call_count,2)
            get.assert_called_once_with('users/student','test-token')

    def test_avatar_image_format(self):
        self.assertEqual(campus.image_type(b'\x89PNG\r\n\x1a\nexample'),'image/png')
        self.assertEqual(campus.image_type(b'RIFF1234WEBPtest'),'image/webp')
        self.assertIsNone(campus.image_type(b'<svg onload="alert(1)"></svg>'))

    def test_avatar_override_used_without_api_token(self):
        url = 'https://cdn.intra.42.fr/users/example/small_student.jpg'
        image = ('image/jpeg', b'\xff\xd8\xfftest')
        with patch.object(campus,'_AVATAR_CACHE',None), patch.object(campus,'current_login',return_value='student'), patch.object(campus,'avatar_override',return_value=url), patch.object(campus,'token',return_value=None), patch.object(campus,'download_avatar',return_value=image), patch.object(campus,'api_get') as get:
            self.assertEqual(campus.avatar_data('student'),image)
            self.assertEqual(campus.profile_data()['avatar_urls'],[url])
            get.assert_not_called()

    def test_local_photo_survives_cdn_failure_and_is_private(self):
        body = b'\xff\xd8\xfftest'
        with patch.object(campus,'current_login',return_value='student'), patch.object(campus,'token') as token:
            self.assertTrue(campus.change_avatar(body)['uploaded'])
            self.assertEqual(campus.avatar_file('student','uploaded').stat().st_mode & 0o777,0o600)
            self.assertEqual(campus.avatar_data('student'),('image/jpeg',body))
            self.assertIsNone(campus.read_avatar_file('other','uploaded'))
            token.assert_not_called()
            self.assertFalse(campus.change_avatar()['uploaded'])

    def test_downloaded_photo_survives_token_expiry(self):
        body = b'\xff\xd8\xfftest'
        campus.remember_avatar('student',('image/jpeg',body))
        with patch.object(campus,'current_login',return_value='student'), patch.object(campus,'token',return_value=None):
            self.assertEqual(campus.avatar_data('student'),('image/jpeg',body))

    def test_python_registration_requires_entry_and_dated_campus_session(self):
        now = datetime(2026, 11, 26, 12, tzinfo=timezone.utc)
        session = {'campus_id': 1, 'cursus_id': 21, 'is_subscriptable': True,
                   'begin_at': '2026-11-25T00:00:00Z', 'end_at': '2026-11-27T00:00:00Z'}
        def check(name, **changes):
            return campus.project_availability({'name': name, 'project_sessions': [dict(session, **changes)]}, 21, [1], now)
        self.assertEqual(check('Python for Data Science'), 'open')
        self.assertEqual(check('Python - 0 - Starting'), 'unknown')
        self.assertEqual(check('Python - 1 - Array'), 'unknown')
        self.assertEqual(check('Python for Data Science', begin_at=None, end_at=None), 'unknown')
        self.assertEqual(check('Python for Data Science', campus_id=None), 'unknown')
        self.assertEqual(check('Python for Data Science', cursus_id=None), 'unknown')
        self.assertEqual(check('Python for Data Science', campus_id=2), 'unknown')
        self.assertEqual(check('Python for Data Science', is_subscriptable=False), 'closed')
        self.assertEqual(check('Python for Data Science', end_at='2026-11-25T00:00:00Z'), 'closed')
        self.assertEqual(check('Python for Data Science', begin_at='2026-11-27T00:00:00Z'), 'closed')
