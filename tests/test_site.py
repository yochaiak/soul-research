"""The website checks must notice every way in which the site can fall behind."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import check_site
import prepare_site
import study_library

CURRENT = {'engine': '0.4.0', 'souldex-desktop': '0.74.0', 'soul-compress': '0.3.1'}
COMMIT = 'a' * 40


class Site:
    """A website that exists only in memory."""
    base = check_site.SITE

    def __init__(self, pages):
        self.pages = pages

    def read(self, name, body):
        return (self.pages[name].encode(), '') if name in self.pages else (None, 'does not exist')


def example():
    engine = '<p data-current="engine">Engine 0.4.0</p>'
    desktop = '<p data-current="souldex-desktop">Desktop 0.74.0</p>'
    compress = '<p data-current="soul-compress">Compress 0.3.1</p>'
    tag = '<a href="https://github.com/yochaiak/soul-engine/releases/tag/v0.4.0">Engine</a>'
    app = '<a href="https://github.com/yochaiak/souldex-public/releases/tag/desktop-v0.74.0">Desktop</a>'
    packer = '<a href="https://github.com/yochaiak/soul-compress/releases/tag/v0.3.1">Compress</a>'
    download = '<a href="https://github.com/yochaiak/soul-engine/releases/download/v0.4.0/SOUL-Engine-0.4.0-SOURCE.tar.gz">Source</a>'
    study = f'<a href="https://github.com/yochaiak/soul-research/tree/{COMMIT}/reproductions/one">Study</a>'
    return {
        'index.html': engine + desktop + compress + '<a href="projects.html">P</a><a href="build.html#install">B</a>'
                      '<a href="updates.html">U</a><a href="library.html">L</a><a href="roadmap.html">R</a><a href="compression.html">C</a>',
        'projects.html': engine + desktop + compress, 'compression.html': compress, 'build.html': engine + download + '<h2 id="install">Install</h2>',
        'updates.html': tag + app + packer, 'roadmap.html': tag, 'library.html': study,
    }


class FindsProblems(unittest.TestCase):
    def check(self, pages, current=CURRENT, studies=('reproductions/one',), files=None, state='ok'):
        answer = lambda links: [(url, state, 'answered 403') for url in links]
        return check_site.check(Site(pages), current, studies, files or {'build.html': pages['build.html'].encode()}, answer)

    def one(self, expected, pages=None, **options):
        problems = self.check(pages or example(), **options)[0]
        self.assertEqual([p for p in problems if expected in p], problems)
        self.assertTrue(problems, expected)

    def change(self, name, old, new):
        pages = example()
        self.assertIn(old, pages[name])
        pages[name] = pages[name].replace(old, new)
        return pages

    def test_current_site_passes(self):
        self.assertEqual(self.check(example())[:2], ([], []))

    def test_new_engine_release(self):
        problems = self.check(example(), current={**CURRENT, 'engine': '0.5.0'})[0]
        for name in ('index.html', 'projects.html', 'build.html', 'updates.html', 'roadmap.html'):
            self.assertTrue(any(p.startswith(name) for p in problems), name)
        self.assertIn('build.html still offers files of SOUL Engine 0.4.0', problems)

    def test_new_desktop_release(self):
        problems = self.check(example(), current={**CURRENT, 'souldex-desktop': '0.75.0'})[0]
        self.assertEqual(len(problems), 3)

    def test_new_compress_release(self):
        problems = self.check(example(), current={**CURRENT, 'soul-compress': '0.4.0'})[0]
        self.assertEqual(sorted(p.split()[0] for p in problems), ['compression.html', 'index.html', 'projects.html', 'updates.html'])

    def test_label_was_removed(self):
        self.one('does not say which SOUL Engine release', self.change('index.html', 'data-current="engine"', 'class="x"'))

    def test_old_download_in_a_command(self):
        self.one('SOUL Engine 0.3.2', self.change('build.html', '<h2', 'tar -xzf SOUL-Engine-0.3.2-SOURCE.tar.gz<h2'))

    def test_study_without_an_entry(self):
        self.one('reproductions/two is on main but not on the website', studies=('reproductions/one', 'reproductions/two'))

    def test_study_name_must_match_completely(self):
        self.one('reproductions/on is on main', studies=('reproductions/one', 'reproductions/on'))

    def test_page_not_published_yet(self):
        self.one('build.html on the website is not the version on main', files={'build.html': b'newer'})
        self.one('weak.html on the website does not exist', files={'weak.html': b'new page'})

    def test_broken_internal_link_and_section(self):
        self.one('links to gone.html, which does not exist', self.change('updates.html', '<a', '<a href="gone.html">x</a><a'))
        self.one('build.html#install, which has no such section', self.change('build.html', 'id="install"', 'id="setup"'))
        self.one('links to gone.png', self.change('updates.html', '<a', '<img src="gone.png"><a'))

    def test_external_links(self):
        self.assertTrue(self.check(example(), state='broken')[0])
        problems, unclear, _ = self.check(example(), state='unclear')
        self.assertEqual(problems, [])
        self.assertTrue(unclear)

    def test_answers_of_other_servers(self):
        for answer, url, expected in (((200, b''), 'https://example.org/', 'ok'), ((404, 'answered 404'), 'https://example.org/', 'broken'),
                                      ((0, 'no such host'), 'https://example.invalid/', 'broken'),
                                      ((403, 'answered 403'), 'https://example.org/', 'unclear'), ((0, 'no answer'), 'https://example.org/', 'unclear'),
                                      ((403, 'answered 403'), 'https://github.com/yochaiak/soul-engine', 'broken')):
            with self.subTest(answer=answer, url=url), mock.patch.object(check_site, 'fetch', return_value=answer):
                self.assertEqual(check_site.probe(url)[0], expected)

    def test_links_into_this_repository_are_checked_here(self):
        for version, commit in ((COMMIT, COMMIT), ('main', 'HEAD')):
            url = f'https://github.com/yochaiak/soul-research/blob/{version}/reproductions/one/README.md'
            for has_path, expected in ((True, 'ok'), (False, 'broken')):
                with self.subTest(version=version, has_path=has_path), mock.patch.object(check_site, 'git', side_effect=[True, has_path]) as git:
                    self.assertEqual(check_site.probe(url)[0], expected)
                    git.assert_called_with('cat-file', '-e', f'{commit}:reproductions/one/README.md')

    def test_highest_stable_release(self):
        releases = [dict(tag_name=t, draft=d, prerelease=p) for t, d, p in (
            ('v0.9.0', False, False), ('v0.10.0', False, False), ('v0.11.0', False, True), ('v0.12.0', True, False),
            ('v0.13.0-rc.1', False, False), ('enterprise-v9.0.0', False, False), ('desktop-v0.74.0', False, False))]
        self.assertEqual(check_site.newest(releases, 'v'), '0.10.0')
        self.assertEqual(check_site.newest(releases, 'desktop-v'), '0.74.0')
        self.assertIsNone(check_site.newest([], 'v'))

    def test_report_says_what_to_do(self):
        text = check_site.report('site', ['index.html is old'], [], ['fact'])
        self.assertIn('behind or broken', text)
        self.assertIn('docs/publishing.md', text)
        self.assertIn('Website check: current', check_site.report('site', [], [], []))


class PreparesTheSite(unittest.TestCase):
    def folder(self, *names):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name).resolve()
        for name in names:
            (folder / name).write_text('old', encoding='utf-8')
        subprocess.run(['git', 'init', '-q', folder], check=True)
        return folder

    def test_copies_pages_and_lists_every_file(self):
        folder = self.folder('.nojekyll', 'index.html', 'archive.html')
        self.assertIn('index.html', prepare_site.prepare(folder))
        for name in prepare_site.site_files():
            self.assertEqual((folder / name).read_bytes(), prepare_site.published(name))
        rows = dict(reversed(line.split('  ', 1)) for line in (folder / prepare_site.INVENTORY).read_text().splitlines())
        self.assertEqual(set(rows), {'.nojekyll', 'archive.html', *prepare_site.site_files()})
        for name, digest in rows.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), digest)
        self.assertEqual(prepare_site.prepare(folder), [])

    def test_refuses_another_folder(self):
        with self.assertRaisesRegex(ValueError, 'not a checkout of gh-pages'):
            prepare_site.prepare(self.folder('index.html'))

    def test_guides_lead_to_their_web_version(self):
        folder = self.folder('page.html')
        (folder / 'page.html').write_text('<a href="docs/a.md">1</a><a href="docs/a.md#b">2</a><a href="c.md.html">3</a>'
                                          '<a href="https://example.org/d.md">4</a>', encoding='utf-8')
        self.assertEqual(prepare_site.published('page.html', folder).decode(),
                         '<a href="docs/a.md.html">1</a><a href="docs/a.md.html#b">2</a><a href="c.md.html">3</a>'
                         '<a href="https://example.org/d.md">4</a>')


class RepositoryPages(unittest.TestCase):
    def test_all_pages_name_the_same_releases(self):
        pages = {name: check_site.Page(prepare_site.published(name).decode()) for name in prepare_site.site_files() if name.endswith('.html')}
        current = {key: check_site.VERSION.findall(text)[0] for key, text in pages['index.html'].labels}
        self.assertEqual(check_site.check_releases(pages, current), [])

    def test_every_study_is_in_the_library(self):
        self.assertEqual(study_library.PAGE.read_text(encoding='utf-8'), study_library.render(study_library.load()))
        pages = {name: check_site.Page((ROOT / name).read_text(encoding='utf-8')) for name in ('library.html', 'updates.html')}
        self.assertEqual(check_site.check_studies(pages, study_library.packages()), [])

    def test_library_rejects_an_incomplete_catalog(self):
        data = json.loads(study_library.CATALOG.read_text(encoding='utf-8'))
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'catalog.json'
            for change, message in ((lambda s: s.pop(), 'Missing from'), (lambda s: s.append(s[0]), 'listed twice'),
                                    (lambda s: s[0].update(report='NONE.md'), 'No such report'), (lambda s: s[0].update(date='soon'), 'soon')):
                broken = json.loads(json.dumps(data))
                change(broken['groups'][0]['studies'])
                path.write_text(json.dumps(broken), encoding='utf-8')
                with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                    study_library.load(path)

    def test_roadmap_matches_its_data(self):
        spec = importlib.util.spec_from_file_location('roadmap', ROOT / 'tools/public-roadmap/build.py')
        roadmap = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(roadmap)
        data = json.loads((ROOT / 'data/public-roadmap.json').read_text(encoding='utf-8'))
        self.assertEqual((ROOT / 'roadmap.html').read_text(encoding='utf-8'), roadmap.render(data))


if __name__ == '__main__':
    unittest.main()
