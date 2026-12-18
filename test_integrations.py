import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from urllib.error import HTTPError
from src.elevenlabs_tts import synthesize, segment_srt
from src.uplika import make_manifest, unpack_result


class IntegrationTests(TestCase):
    def test_elevenlabs_success_and_request(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / 'segment.mp3'
            with mock.patch('urllib.request.urlopen') as urlopen:
                response = urlopen.return_value.__enter__.return_value
                response.headers.get_content_type.return_value = 'audio/mpeg'
                response.read.return_value = b'ID3' + b'0' * 300
                synthesize('A new chapter begins.', target, voice_id='voice', model_id='model', api_key='test')
                self.assertEqual(target.read_bytes(), response.read.return_value)
                request = urlopen.call_args.args[0]
                self.assertIn('/voice?', request.full_url)
                self.assertEqual(json.loads(request.data)['model_id'], 'model')
                self.assertEqual(request.get_header('Xi-api-key'), 'test')

    def test_elevenlabs_missing_key(self):
        with self.assertRaises(ValueError):
            synthesize('text', 'unused.mp3', voice_id='voice', model_id='model', api_key='')

    def test_elevenlabs_error_preserves_file(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / 'segment.mp3'
            target.write_bytes(b'old')
            with mock.patch('urllib.request.urlopen', side_effect=HTTPError('https://example.com', 401, 'unauthorized', {}, None)):
                with self.assertRaisesRegex(RuntimeError, 'HTTP 401'):
                    synthesize('text', target, voice_id='voice', model_id='model', api_key='test')
            self.assertEqual(target.read_bytes(), b'old')

    def test_subtitle_timestamp(self):
        self.assertIn('00:01:05,250', segment_srt('Narration', 65.25))
        with self.assertRaises(RuntimeError):
            segment_srt('Narration', 0)

    def test_manifest_private_draft(self):
        with TemporaryDirectory() as directory:
            video = Path(directory) / 'video.mp4'
            video.write_bytes(b'sample')
            result = make_manifest(video, 'Title', 'Caption', ['youtube', 'instagram', 'youtube'])
            self.assertTrue(result['draft'])
            self.assertEqual(result['options']['youtube']['privacyStatus'], 'private')
            self.assertEqual(result['channels'], ['youtube', 'instagram'])
            self.assertTrue(result['options']['instagram']['isAiGenerated'])
            self.assertTrue(result['aiGenerated'])

    def test_manifest_validation(self):
        with TemporaryDirectory() as directory:
            video = Path(directory) / 'video.mp4'
            video.write_bytes(b'sample')
            with self.assertRaises(ValueError):
                make_manifest(video, '', 'caption', ['youtube'])
            with self.assertRaises(ValueError):
                make_manifest(video, 'title', 'x' * 2201, ['tiktok'])
            with self.assertRaises(ValueError):
                make_manifest(video, 'title', 'caption', ['unsupported'])
            with self.assertRaises(ValueError):
                make_manifest(Path(directory) / 'missing.mp4', 'title', '', ['youtube'])

    def test_mcp_response(self):
        response = mock.Mock(isError=False, structuredContent=None)
        response.content = [mock.Mock(type='text', text='{"data":{"id":"draft"}}')]
        self.assertEqual(unpack_result(response), {'id': 'draft'})
        response.isError = True
        with self.assertRaises(RuntimeError):
            unpack_result(response)


if __name__ == '__main__':
    import unittest
    unittest.main()
