from conftest import ROOT, html

URLS = ["/", "/about/", "/blog/", "/notes/", "/blog/init-blog/", "/notes/macos-sd-card-read-only/"]


def test_all_urls_build(site):
    for u in URLS:
        rel = u.strip("/")
        assert (site / rel / "index.html" if rel else site / "index.html").exists(), u


def test_theme_detached():
    top = (ROOT / "config.toml").read_text().split("[markdown")[0]
    assert "theme =" not in top


def test_nav_order_and_labels(site):
    nav = html(site, "/").select_one('nav[aria-label="Primary"]')
    assert [a.get_text(strip=True) for a in nav.select("a.nav__link")] == ["Work", "Writing", "Resume", "About"]


def test_skip_link_and_main(site):
    s = html(site, "/")
    assert s.select_one('a.skip-link[href="#main"]') and s.select_one("main#main")


def test_icon_links_have_aria(site):
    links = html(site, "/").select("header a.icon-link")
    assert links
    for a in links:
        assert a.get("aria-label")


def test_fonts_and_css_linked(site):
    hrefs = [l["href"] for l in html(site, "/").select("link[rel=stylesheet]")]
    assert any("fonts.googleapis.com/css2" in h and "Instrument+Serif" in h and "Geist+Mono" in h and "Lora" in h for h in hrefs)
    assert any(h.endswith("/theme.css") for h in hrefs) and any(h.endswith("/giallo.css") for h in hrefs)


def test_author_typo_fixed(site):
    assert "ßrian" not in (site / "index.html").read_text()
    assert "Brian Duenas" in html(site, "/").select_one("footer").get_text()


def test_404(site):
    assert "Page not found" in (site / "404.html").read_text()


def test_internal_section_links_keep_trailing_slash(site):
    # /blog, /resume, /about without a slash cost a redirect on GitHub Pages
    hrefs = [a["href"] for a in html(site, "/").select("a[href]")]
    for h in hrefs:
        if h.startswith("https://bduenas.com/") and "." not in h.rsplit("/", 1)[-1] and "#" not in h:
            assert h.endswith("/"), h


def test_favicon_from_initials(site):
    head = html(site, "/").select_one("head")
    assert head.select_one('link[rel="icon"][href$="/favicon.ico"]')
    assert head.select_one('link[rel="icon"][type="image/png"][href$="/favicon-32.png"]')
    assert head.select_one('link[rel="apple-touch-icon"][href$="/apple-touch-icon.png"]')
    ico = (site / "favicon.ico").read_bytes()
    assert ico[:4] == b"\x00\x00\x01\x00" and int.from_bytes(ico[4:6], "little") >= 3  # 16/32/48
    for name in ["favicon-32.png", "apple-touch-icon.png"]:
        assert (site / name).read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", name


def test_no_em_dashes_in_rendered_pages(site):
    for u in ["/", "/resume/", "/blog/", "/about/"]:
        assert "\u2014" not in (site / u.strip("/") / "index.html" if u != "/" else site / "index.html").read_text(), u


def test_no_theme_submodule():
    assert not (ROOT / "themes").exists()
    assert not (ROOT / ".gitmodules").exists()


SEO_PAGES = ["/", "/resume/", "/blog/", "/about/", "/notes/macos-sd-card-read-only/"]


def test_canonical_and_og_url_on_every_page(site):
    for u in SEO_PAGES:
        s = html(site, u)
        want = "https://bduenas.com" + u
        assert s.select_one('link[rel="canonical"]')["href"] == want, u
        assert s.select_one('meta[property="og:url"]')["content"] == want, u


def test_person_structured_data_on_home(site):
    import json
    blocks = [json.loads(t.string) for t in html(site, "/").select('script[type="application/ld+json"]')]
    person = next(b for b in blocks if b.get("@type") == "Person")
    assert person["name"] == "Brian Duenas" and person["url"] == "https://bduenas.com/"
    assert person["jobTitle"] == "Member of Technical Staff"
    assert person["worksFor"] == {"@type": "Organization", "name": "IBM"}
    assert person["image"] == "https://bduenas.com/images/profile.jpg"
    assert set(person["sameAs"]) == {"https://github.com/brian316", "https://www.linkedin.com/in/duenas-brian", "https://gathrlyapp.com/"}
    assert "alternateName" in person and "bduenas" in person["alternateName"]
    assert "email" not in person and "telephone" not in person
    site_block = next(b for b in blocks if b.get("@type") == "WebSite")
    assert site_block["url"] == "https://bduenas.com/"


def test_page_titles_lead_with_name(site):
    assert html(site, "/").title.get_text(strip=True) == "Brian Duenas | Software Engineer"
    assert html(site, "/resume/").title.get_text(strip=True).endswith("Brian Duenas")


def test_404_not_indexed_and_no_canonical(site):
    from bs4 import BeautifulSoup
    s = BeautifulSoup((site / "404.html").read_text(), "html.parser")
    assert not s.select_one('link[rel="canonical"]')
    assert s.select_one('meta[name="robots"]')["content"] == "noindex"


def test_unique_descriptions_and_matching_og_description(site):
    seen = set()
    for u in SEO_PAGES:
        s = html(site, u)
        desc = s.select_one('meta[name="description"]')["content"]
        og_desc = s.select_one('meta[property="og:description"]')["content"]
        assert desc and desc == og_desc, u
        assert desc not in seen, (u, desc)
        seen.add(desc)
        assert not s.select_one('meta[name="robots"]'), u


def test_post_og_type_is_article(site):
    assert html(site, "/notes/macos-sd-card-read-only/").select_one('meta[property="og:type"]')["content"] == "article"
    assert html(site, "/").select_one('meta[property="og:type"]')["content"] == "website"


def test_noindex_pages_marked_and_excluded_from_sitemap(site):
    import xml.etree.ElementTree as ET
    for u in ["/notes/", "/blog/init-blog/"]:
        robots = html(site, u).select_one('meta[name="robots"]')
        assert robots and robots["content"] == "noindex, follow", u
    root = ET.fromstring((site / "sitemap.xml").read_text())
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {el.text for el in root.findall("s:url/s:loc", ns)}
    assert locs == {"https://bduenas.com" + u for u in SEO_PAGES}
