import unittest
from unittest.mock import patch
import httpx
from backend.providers import Profile, complete, limit_context

class TokenLimits(unittest.IsolatedAsyncioTestCase):
    async def test_payload(self):
        for output in (None, 200000):
            for parameter in ('max_tokens', 'max_completion_tokens'):
                p = Profile(name='test', base='https://example.com/v1', model='test', context=4000000, output=output, tokens=parameter, stream=False).model_dump()
                def respond(request):
                    import json
                    body = json.loads(request.content)
                    if output is None:
                        self.assertNotIn('max_tokens', body)
                        self.assertNotIn('max_completion_tokens', body)
                    else:
                        self.assertEqual(body[parameter], output)
                    return httpx.Response(200, json={'choices':[{'message':{'content':'ok'}}]})
                with patch('backend.providers.client', return_value=httpx.AsyncClient(base_url=p['base']+'/', transport=httpx.MockTransport(respond))):
                    msg, _ = await complete(p, [{'role':'system','content':'test'}, {'role':'user','content':'hello'}], [], 'native', lambda _: None)
                    self.assertEqual(msg['content'], 'ok')
    def test_context(self):
        p = Profile(name='test', base='https://example.com', model='test', context=4000000, output=None).model_dump()
        messages = [{'role':'system','content':'test'}, {'role':'user','content':'hello'}]
        self.assertEqual(limit_context(messages,p),messages)
        with self.assertRaises(ValueError):
            Profile(name='test',base='https://example.com',model='test',context=0,output=None)
