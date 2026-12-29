"""Offline coverage of composer intake, hook selection and assisted research contracts."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import models
import script_brief as scripts
from director_lab import studio as director
from research_lab import studio as research


SCRIPT = ("**VML:** Bachcha ro raha hai. ‘Chup ho jao’ ki jagah kya bolun?\n"
          "Navneet — Kaho, ‘Main yahin hoon. Ek hug chahiye, ya bas paas baithun?’")


class Intake(TestCase):
    def test_no_call_during_preview(self):
        with patch.object(models, 'ask', side_effect=AssertionError), \
             patch.object(models, 'agent_request', side_effect=AssertionError), \
             patch.object(models, 'request', side_effect=AssertionError):
            preview = scripts.brief(SCRIPT)
            self.assertEqual(preview, scripts.brief(SCRIPT))
            self.assertEqual(preview['counts'], {'Vimal': 1, 'Navnidhi': 1})
            self.assertEqual(preview['turnCount'], 2)
            self.assertEqual(preview['speakers'], ['Vimal', 'Navnidhi'])
            self.assertEqual(preview['wordCount'], sum(len(t['text'].split()) for t in preview['turns']))
            self.assertIn('crying child', preview['queries'])
            self.assertFalse(any('hugging' in query for query in preview['queries']))
            self.assertEqual(preview['hooks'][0]['text'], '‘Chup ho jao’ ki jagah kya bolun?')
            for hook in preview['hooks']:
                turn = preview['turns'][hook['turn'] - 1]
                self.assertIn(hook['text'], turn['text'])
                self.assertEqual(hook['speaker'], turn['speaker'])
                self.assertEqual(hook['text'].count('‘'), hook['text'].count('’'))
            plan = scripts.plan(SCRIPT)
            self.assertEqual(plan['turns'][1]['speed'], 1)
            for preview_turn, output in zip(preview['turns'], scripts.parse_script(SCRIPT)):
                self.assertEqual((output['text'], output['speaker']),
                                 (preview_turn['text'], preview_turn['speaker']))
                self.assertEqual(output['cuts'], [])
                self.assertEqual(len(output['id']), 16)

    def test_markdown_times_and_metadata(self):
        raw = ("\ufeff## **Vimal**: Is breakfast at 7:30?\n"
               "7:30 works for me.\n"
               "[00:05] _Dr. Navnidhi_ — Yes, 7:30.\n"
               "2. **VML:** Could we eat together?\n"
               "> [00:12 – 00:19] [Navneeti] Sure!\n"
               "(Body speed 1.15x)\nhttps://example.org/notes")
        parsed = scripts.plan(raw)
        self.assertEqual([t['speaker'] for t in parsed['turns']], list(scripts.HOSTS) * 2)
        self.assertEqual(parsed['turns'][0]['text'], 'Is breakfast at 7:30?\n7:30 works for me.')
        self.assertEqual(parsed['turns'][1]['text'], 'Yes, 7:30.')
        self.assertEqual(parsed['turns'][3]['text'], 'Sure!')
        self.assertEqual(parsed['turns'][3]['speed'], 1.15)
        self.assertEqual(parsed['directions'], ['(Body speed 1.15x)'])
        self.assertEqual(parsed['links'], ['https://example.org/notes'])

    def test_subtitles_and_devanagari(self):
        raw = ("1\n00:00:00,000 --> 00:00:02,100\nविमल: बच्चा रो रहा है।\n"
               "\n2\n00:00:02,200 --> 00:00:05,600\nनवनिधि: बोलो, ‘मैं यहीं हूँ।’")
        b = scripts.brief(raw)
        self.assertEqual(b['turns'], [dict(speaker='Vimal',text='बच्चा रो रहा है।'),
                                      dict(speaker='Navnidhi',text='बोलो, ‘मैं यहीं हूँ।’')])
        self.assertIn('crying child', b['queries'])

    def test_single_speaker_and_continuations(self):
        preview = scripts.brief('Can we play?\nJust for a minute.', 'Navnidhi')
        self.assertEqual(preview['turns'], [dict(speaker='Navnidhi',
                                                  text='Can we play?\nJust for a minute.')])
        self.assertEqual(preview['counts']['Vimal'], 0)
        self.assertEqual(scripts.brief('Vimal:\nHello!\nNavnidhi:\nHi.')['turnCount'], 2)
        self.assertEqual(scripts.brief('**Vimal**\nWhy?\n**Navnidhi**\nBecause.')['turnCount'], 2)

    def test_no_guessing_and_limits(self):
        for script in ('Whose line?', 'Unlabelled\nVimal: Hello', 'Sir: Hello\nUnknown: Text',
                       'VML: Hello Navneet: Hi', 'Vimal:\nNavnidhi: Hello',
                       'Navnidhi: ' + 'x'*4000, 'Vimal: OK\n'*121, ' ', None, 12,
                       'Vimal: Watch https://example.test now', 'Vimal: Why?\nमाँ: क्यों?'):
            with self.subTest(script=str(script)[:35]), self.assertRaises(ValueError):
                scripts.brief(script)
        with self.assertRaises(ValueError):
            scripts.brief('Hello', 'auto')
        with self.assertRaises(ValueError):
            scripts.brief('Hi', 'Chris')

    def test_local_search_suggestions(self):
        preview = scripts.brief('Sir: Is the new school phone ban in the news?\n'
                                'Psychologist: We should check the report.')
        self.assertIn('school phone ban', preview['queries'][0])
        self.assertIn('original source', preview['queries'][0])
        self.assertIn('child using phone', preview['queries'])
        self.assertNotIn('sources', preview)


class Research(TestCase):
    def setUp(self):
        self.turns = scripts.brief(SCRIPT)['turns']
        self.photo = dict(title='News story', url='https://news.example.org/report',
                          finding='A reported interview', kind='news',
                          visualUrl='https://news.example.org/photographs',
                          rights='Check editorial licence')
        self.answer = dict(summary='Review this article.', sources=[self.photo],
                           hooks=[dict(turn=1, text='Invented statistic!'),
                                  dict(turn=2, text='Ek hug chahiye, ya bas paas baithun?')],
                           turns=[dict(turn=1, query='crying child'), dict(turn=2, query='parent listening')])

    def test_assisted_research_is_a_single_request(self):
        r = dict(stage='research', draft=dict(turns=self.turns))
        r['brief'] = director.direct(r, False)
        before = deepcopy(r)
        with patch.object(research, 'ask_json', return_value=self.answer) as ask, \
             patch.object(models, 'request', side_effect=AssertionError):
            result = research.research(r, [], True)
        ask.assert_called_once()
        self.assertTrue(ask.call_args.kwargs['web'])
        prompt = ask.call_args.args[1]
        self.assertIn('credible news', prompt)
        self.assertIn('visualUrl', prompt)
        self.assertIn('verbatim', prompt)
        self.assertEqual(result['sources'][0], dict(self.photo, requiresRightsReview=True))
        self.assertEqual(result['hooks'][0]['text'], self.answer['hooks'][1]['text'])
        self.assertFalse(any('Invented' in h['text'] for h in result['hooks']))
        self.assertEqual(before, r)

    def test_manual_research_same_visual_contract(self):
        with patch.object(models, 'ask', return_value=json.dumps(self.answer)) as ask:
            result = models.direct(dict(provider='codex', op='research', input=dict(script=self.turns)))
        ask.assert_called_once()
        self.assertEqual(result['sources'][0], dict(self.photo, requiresRightsReview=True))
        self.assertEqual(result['hooks'][0]['text'], self.answer['hooks'][1]['text'])

    def test_crying_child_uses_comfort_sources_not_general_family_time(self):
        brief = director.direct(dict(draft=dict(turns=self.turns)),False)
        general = dict(title='Time together', finding='Family connection and time at work',
                       url='https://example.org/time')
        related = dict(title='Crying child', finding='Comforting an upset toddler',
                       url='https://example.org/comfort')
        with TemporaryDirectory() as tmp, patch.object(research,'DATA',Path(tmp)):
            path = Path(tmp)/'evidence.json'
            path.write_text(json.dumps([general]))
            self.assertEqual(research.local_sources(brief),[])
            path.write_text(json.dumps([general,related]))
            self.assertEqual(research.local_sources(brief),[related])
            self.assertEqual(research.local_sources(dict(turns=brief['turns'][:1])),[related])

    def test_local_research_no_web(self):
        r = dict(stage='research', draft=dict(turns=self.turns))
        r['brief'] = director.direct(r, False)
        with patch.object(research, 'ask_json', side_effect=AssertionError), \
             patch.object(research, 'local_sources', return_value=[]):
            result = research.research(r, [], False)
        self.assertEqual(result['hooks'], scripts.brief(SCRIPT)['hooks'])
        self.assertEqual(result['sources'], [])

    def test_untrusted_links_and_hooks(self):
        for link in (None, {}, 'http://example.org', 'javascript:alert(1)', 'data:text/html,x',
                     'https://login@example.org/news', 'https://[invalid', 'https://bad url/'):
            self.assertEqual(research.sources([dict(self.photo,url=link)]), [])
            item = research.sources([dict(self.photo, visualUrl=link)])[0]
            self.assertNotIn('visualUrl', item)
        answer = scripts.hooks(self.turns, [None, dict(turn=True, text='False'), dict(turn=1, text='Chup ho jao')])
        self.assertTrue(all(h['text'] != 'Chup ho jao' for h in answer))
        self.assertEqual(len(answer), len({h['text'] for h in answer}))
