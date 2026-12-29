import html
import re
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch, Mock
import requests
import utils
from occupations import OCCUPATIONS

from career_app import app, SITE_URL, get_chat_response
from catalog import CAREERS

class CareerMatchTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True, SESSION_COOKIE_SECURE=False)
        self.client=app.test_client()
        self.client.get("/quiz")
        with self.client.session_transaction() as sess:
            self.csrf=sess["csrf_token"]

    def test_indexable_public_pages(self):
        for path in ('/', '/quiz', '/career-explorer', '/faq'):
            with self.subTest(path=path):
                response=self.client.get(path)
                self.assertEqual(response.status_code,200)
                text=response.get_data(as_text=True)
                self.assertIn(f'rel="canonical" href="{SITE_URL}{path}"',text)
                self.assertIn('name="description"',text)
                self.assertIn('index, follow',text)
                self.assertNotIn('careermatchai.xyz',text)

    def test_sitemap_all_urls_are_canonical_and_work(self):
        response=self.client.get('/sitemap.xml')
        self.assertEqual(response.status_code,200)
        root=ET.fromstring(response.data)
        urls=[el.text for el in root.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
        self.assertEqual(len(urls),len(CAREERS)+4)
        self.assertEqual(len(set(urls)),len(urls))
        for url in urls:
            self.assertTrue(url.startswith(SITE_URL))
            self.assertNotIn('?',url)
            r=self.client.get(url.removeprefix(SITE_URL))
            self.assertEqual(r.status_code,200,url)
            self.assertIn(f'rel="canonical" href="{url}"',r.get_data(as_text=True))

    def test_homepage_search_metadata(self):
        body = self.client.get("/").get_data(as_text=True)
        self.assertIn("<title>CareerMatch | Career Exploration Platform</title>", body)
        self.assertIn('name="description" content="Explore and get matched with careers in technology based on your interests and personality!"', body)
        self.assertIn('property="og:title" content="CareerMatch | Career Exploration Platform"', body)

    def test_browser_titles_match_page_headlines(self):
        pages = ["/quiz", "/career-explorer", "/faq", "/chatbot/",
                 "/chatbot/data-scientist", "/volunteer?career=data-scientist", "/unknown-page"]
        pages += [f"/career/{career['slug']}" for career in CAREERS]
        with patch("utils.get_career_data", return_value=None):
            responses = [(path, self.client.get(path)) for path in pages]
        results = self.client.post("/quiz", data={"csrf_token": self.csrf, "interests": "ai",
                   "skills": "ai", "strengths": "research", "personality": "research"})
        responses.append(("quiz results", results))
        for path, response in responses:
            with self.subTest(path=path):
                body = response.get_data(as_text=True)
                title = re.search(r"<title>(.*?)</title>", body, re.S)
                headline = re.search(r"<h1[^>]*>(.*?)</h1>", body, re.S)
                self.assertIsNotNone(title, path)
                self.assertIsNotNone(headline, path)
                self.assertEqual(html.unescape(title.group(1)).strip(),
                                 html.unescape(headline.group(1)).strip() + " | CareerMatch")

    def test_robots(self):
        r=self.client.get('/robots.txt')
        self.assertEqual(r.status_code,200)
        self.assertIn(f'Sitemap: {SITE_URL}/sitemap.xml',r.get_data(as_text=True))

    def test_aliases_and_old_host(self):
        for alias, slug in [('software-engineer','software-developer'),('Software%20Developer','software-developer'),('UI/UX%20Designer','ui-ux-designer')]:
            r=self.client.get('/career/'+alias)
            self.assertEqual(r.status_code,301)
            self.assertTrue(r.location.endswith('/career/'+slug))
        r=self.client.get('/quiz',base_url='https://www.careermatchai.xyz')
        self.assertEqual(r.status_code,308)
        self.assertEqual(r.location,SITE_URL+'/quiz')

    def test_career_fallback_and_404(self):
        with patch('utils.get_career_data',return_value=None):
            r=self.client.get('/career/data-scientist')
            self.assertIn('Live occupation data is temporarily unavailable',r.get_data(as_text=True))
            self.assertIn('Salary data is currently unavailable',r.get_data(as_text=True))
        bad=self.client.get('/career/unknown-career')
        self.assertEqual(bad.status_code,404)
        self.assertIn('noindex',bad.headers['X-Robots-Tag'])

    def test_quiz_varies_by_answers_and_rejects_incomplete(self):
        ai=self.client.post('/quiz',data={'csrf_token':self.csrf,'interests':'ai','skills':'ai','strengths':'research','personality':'research'})
        web=self.client.post('/quiz',data={'csrf_token':self.csrf,'interests':'web','skills':'frontend','strengths':'creative','personality':'agency'})
        self.assertEqual(ai.status_code,200)
        self.assertEqual(web.status_code,200)
        self.assertIn('Machine Learning Engineer',ai.get_data(as_text=True))
        self.assertIn('Frontend Developer',web.get_data(as_text=True))
        self.assertNotEqual(ai.data,web.data)
        self.assertIn('noindex',ai.headers['X-Robots-Tag'])
        self.assertEqual(self.client.post('/quiz',data={'csrf_token':self.csrf}).status_code,400)

    def test_chat_prefill_no_api_get_and_post(self):
        with patch.dict(app.config, {'CAREER_BOT_ENABLED': True}), patch('career_app.get_chat_response',return_value='Start by taking a Python course.') as ai:
            r=self.client.get('/chatbot/data-scientist?question=How%20can%20I%20start%3F')
            self.assertEqual(r.status_code,200)
            self.assertFalse(ai.called)
            self.assertIn('How can I start?',r.get_data(as_text=True))
            self.assertIn('noindex',r.headers['X-Robots-Tag'])
            r=self.client.post('/chatbot/data-scientist',data={'csrf_token':self.csrf,'message':'How can I start?'})
            self.assertEqual(r.status_code,303)
            self.assertEqual(ai.call_count,1)
            r=self.client.get(r.location)
            self.assertIn('Start by taking a Python course.',r.get_data(as_text=True))

    def test_disabled_chat_never_calls_gemini(self):
        with patch.dict(app.config, {'CAREER_BOT_ENABLED': False}), patch('career_app.get_chat_response') as ai:
            with self.client.session_transaction() as sess:
                sess["chat_career"]="data-scientist"
                sess["chat_history"]=[{"role":"user","content":"old message","time":"10:00 AM"}]
            for path in ("/chatbot/", "/chatbot/data-scientist?question=Test"):
                r=self.client.get(path)
                self.assertEqual(r.status_code,200)
                body=html.unescape(r.get_data(as_text=True))
                self.assertIn("Sorry! The Career Bot is currently unavailable. Swapnil ran out of tokens :(",body)
                self.assertNotIn("AI can make mistakes. Please do not enter",body)
                self.assertNotIn("old message",body)
                self.assertIn('class="chat-container chat-paused"',body)
                self.assertIn('placeholder="Career Bot coming back soon!"',body)
                self.assertNotIn('<div class="message-time">',body)
                self.assertRegex(body,r'<input[^>]+id="chatInput"[^>]+disabled')
                self.assertRegex(body,r'<button[^>]+type="submit"[^>]+disabled')
            r=self.client.post("/chatbot/data-scientist",data={"csrf_token":self.csrf,"message":"Test"})
            self.assertEqual(r.status_code,503)
            ai.assert_not_called()

    def test_gemini_http_errors_are_sanitized(self):
        response=Mock(status_code=403)
        response.raise_for_status.side_effect=requests.HTTPError("sensitive provider details",response=response)
        with patch.dict('os.environ', {'GOOGLE_API_KEY':'test-only'}), patch('career_app.requests.post',return_value=response):
            with self.assertLogs(app.logger,level='WARNING') as logs:
                reply=get_chat_response('Test question','technology careers',[])
            self.assertIn("couldn't connect",reply)
            self.assertIn('HTTP 403',' '.join(logs.output))
            self.assertNotIn('sensitive provider details',' '.join(logs.output))

    def test_every_career_has_explicit_occupation_mapping(self):
        self.assertEqual(set(OCCUPATIONS), {c["slug"] for c in CAREERS})
        self.assertEqual(OCCUPATIONS["machine-learning-engineer"],"15-1252.00")
        self.assertEqual(OCCUPATIONS["frontend-developer"],"15-1254.00")
        self.assertEqual(OCCUPATIONS["data-scientist"],"15-2051.00")

    def test_career_api_uses_exact_code_and_national_wage_fallback(self):
        item = {"OnetCode":"15-1252.00","OnetTitle":"Software Developers",
                "Wages":{"StateWagesList":[{"RateType":"Annual","Median":"Data Not Available"}],
                         "NationalWagesList":[{"RateType":"Hourly","Median":"60.25"},{"RateType":"Annual","Median":"125320"}],
                         "WageYear":"2025"},
                "Projections":{"OccupationTitle":"Software Developers",
                    "Projections":[{"StateName":"United States","PerCentChange":"10","EstimatedYear":"2025","ProjectedYear":"2035"}]}}
        with patch.dict('os.environ',{'CAREER_USER_ID':'test','CAREER_API_TOKEN':'test'}), patch('utils._get', return_value={"OccupationDetail":[item]}) as fetch:
            data=utils._career_data("15-1252.00")
            self.assertEqual(fetch.call_count,1)
            self.assertIn("/15-1252.00/",fetch.call_args.args[0])
            self.assertEqual(data["salary_range"],"Annual: $125,320; Hourly: $60.25")
            self.assertEqual(data["wage_region"],"United States")
            self.assertIn("2025–2035",data["growth_projections"])
            self.assertIsNone(utils._career_data("15-1254.00")) # Never silently use a different job.

    def test_career_api_http_errors_are_sanitized(self):
        response=Mock(status_code=401)
        response.raise_for_status.side_effect=requests.HTTPError("private provider details",response=response)
        with patch.dict('os.environ', {'CAREER_USER_ID':'test-user','CAREER_API_TOKEN':' test-token '}), patch('utils.requests.get',return_value=response) as fetch:
            with self.assertLogs("utils",level="WARNING") as logs:
                self.assertIsNone(utils._career_data("15-2051.00"))
            self.assertEqual(fetch.call_args.kwargs["headers"]["Authorization"],"Bearer test-token")
            self.assertIn("HTTP 401"," ".join(logs.output))
            self.assertNotIn("private provider details"," ".join(logs.output))
            self.assertNotIn("test-token"," ".join(logs.output))

    def test_api_failure_is_not_cached(self):
        utils._CACHE.clear()
        with patch("utils._career_data",side_effect=[None,{"title":"Data Scientists"}]) as fetch:
            self.assertIsNone(utils.get_career_data("15-2051.00"))
            self.assertEqual(utils.get_career_data("15-2051.00")["title"],"Data Scientists")
            self.assertEqual(fetch.call_count,2)
        utils._CACHE.clear()

    def test_volunteer_and_assets(self):
        r=self.client.get('/volunteer?career=data-scientist&zip_code=95747')
        self.assertEqual(r.status_code,200)
        self.assertIn('Find local volunteer opportunities',r.get_data(as_text=True))
        self.assertIn('noindex',r.headers['X-Robots-Tag'])
        for path in ['/static/vendor/bootstrap.min.css','/static/vendor/bootstrap.bundle.min.js','/static/vendor/bootstrap-icons.min.css','/static/vendor/fonts/bootstrap-icons.woff','/static/img/social-card.png','/static/img/favicon.ico']:
            response=self.client.get(path)
            self.assertEqual(response.status_code,200,path)
            response.close()

if __name__ == '__main__':
    unittest.main()
