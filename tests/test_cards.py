from kikinagashi.anki import build_query
from kikinagashi.build import Pause, Say, plan_card, show_name
from kikinagashi.cards import clean_text, parse_meanings, parse_note, strip_parentheticals
from kikinagashi.settings import normalize

# Real field HTML from the user's "Japanese Mining" notes (Yomitan / JMdict).
KINBEN = {
    "Front": "<ruby>勤勉<rt>きんべん</rt></ruby>",
    "Reading": "きんべん",
    "Glossary": '<div style="text-align: left;" class="yomitan-glossary"><ol><li data-dictionary="JMdict [2026-05-11]"><i>(adj-na, n, JMdict [2026-05-11])</i> <span><ul data-sc-content="glossary" lang="en" style="list-style-type: circle;"><li>diligent</li><li>hard-working</li><li>industrious</li></ul><ul data-sc-content="antonyms" lang="en" style="list-style-type: &quot;🔄 &quot;;"><li>antonym: <a lang="ja" href="#"><span>怠惰</span></a><span data-sc-content="refGlosses" style="font-size: 65%; vertical-align: middle;"> lazy; idle; indolent; slothful</span></li></ul><ul data-sc-content="examples" lang="ja" style="list-style-type: &quot;🇯🇵 &quot;;"><li>トムはいまや以前にもまして勤勉に働いている。</li><li lang="en" style="list-style-type: &quot;🇬🇧 &quot;;">Tom works more diligently now.</li></ul></span></li></ol></div>',
    "Sentence": "ユルの<b>勤勉</b>さをちょっとは見習え！",
}
KICHOU = {
    "Front": "<ruby>貴重<rt>きちょう</rt></ruby>",
    "Reading": "きちょう",
    "Glossary": '<div style="text-align: left;" class="yomitan-glossary"><ol><li data-dictionary="JMdict [2026-05-11]"><i>(adj-na, n, JMdict [2026-05-11])</i> <span><ul data-sc-content="glossary" lang="en" style="list-style-type: circle;"><li>precious</li><li>valuable</li></ul><ul data-sc-content="examples" lang="ja" style="list-style-type: &quot;🇯🇵 &quot;;"><li>あれは貴重な経験だった。</li><li lang="en" style="list-style-type: &quot;🇬🇧 &quot;;">That was a valuable experience.</li></ul></span></li></ol></div>',
    "Sentence": "<b>貴重</b>な肉を捕ってくるって",
}
TORU = {
    "Front": "<ruby>捕<rt>と</rt></ruby>る",
    "Reading": "とる",
    "Glossary": '<div style="text-align: left;" class="yomitan-glossary"><ol><li data-dictionary="JMdict [2026-05-11]"><i>(v5r, vt, JMdict [2026-05-11])</i> <span><ul data-sc-content="glossary" lang="en" style="list-style-type: circle;"><li>to catch (a wild animal, fish, insect, baseball, etc.)</li><li>to capture</li></ul><ul data-sc-content="examples" lang="ja" style="list-style-type: &quot;🇯🇵 &quot;;"><li>きのう魚を３匹捕った。</li><li lang="en" style="list-style-type: &quot;🇬🇧 &quot;;">I caught three fish yesterday.</li></ul></span></li></ol></div>',
    "Sentence": "ヤマドリ<b>捕った</b>のかよ！",
}


def anki_fields(d):
    return {k: {"value": v, "order": i} for i, (k, v) in enumerate(d.items())}


def test_kinben():
    c = parse_note(anki_fields(KINBEN), 1, "CrunchyRolls::Yomi no Sagai::Na-Adjectives")
    assert c.word == "勤勉"
    assert c.reading == "きんべん"
    assert c.meaning == "diligent, hard-working, industrious"  # antonyms/examples ignored
    assert c.sentence == "ユルの勤勉さをちょっとは見習え！"
    assert c.target == "勤勉"


def test_kichou():
    c = parse_note(KICHOU)  # plain {name: html} also works
    assert (c.word, c.reading) == ("貴重", "きちょう")
    assert c.meaning == "precious, valuable"
    assert c.sentence == "貴重な肉を捕ってくるって"


def test_toru_okurigana_and_parentheses():
    c = parse_note(anki_fields(TORU))
    assert c.word == "捕る"
    assert c.meaning == "to catch (a wild animal, fish, insect, baseball, etc.), to capture"
    assert c.meaning_spoken == "to catch, to capture"
    assert c.sentence == "ヤマドリ捕ったのかよ！"
    assert c.target == "捕った"


def test_meanings_limit_and_fallback():
    many = '<ul data-sc-content="glossary"><li>a</li><li>b</li><li>c</li><li>d</li></ul>'
    assert parse_meanings(many) == ["a", "b", "c"]
    assert parse_meanings("to eat") == ["to eat"]
    assert parse_meanings("") == []


def test_wrong_note_type_skipped():
    assert parse_note({"Front": {"value": "x"}, "Back": {"value": "y"}}) is None


def test_empty_parts_skipped_gracefully():
    c = parse_note({"Front": "<ruby>勤勉<rt>きんべん</rt></ruby>", "Reading": "", "Glossary": "", "Sentence": ""})
    assert c.word == "勤勉" and c.meaning == "" and c.sentence == ""
    segs = plan_card(c, normalize({}))
    spoken = [s.text for s in segs if isinstance(s, Say)]
    assert spoken == ["勤勉", "勤勉", "勤勉"]


def test_clean_text_entities():
    assert clean_text("A&nbsp;&amp;<br>B") == "A & B"
    assert strip_parentheticals("x (a (b) c) y") == "x y"


def test_default_plan_matches_demo_order():
    c = parse_note(KINBEN)
    segs = plan_card(c, normalize({}))
    simple = [(s.text, s.voice) if isinstance(s, Say) else round(s.seconds, 2) for s in segs]
    assert simple == [
        ("勤勉", "ja-JP-NanamiNeural"), 1.5, ("勤勉", "ja-JP-NanamiNeural"),
        ("diligent, hard-working, industrious", "en-US-AriaNeural"), 1.0,
        ("ユルの勤勉さをちょっとは見習え！", "ja-JP-NanamiNeural"), 1.5,
        ("勤勉", "ja-JP-NanamiNeural"), 2.5,
    ]


def test_word_from_kana():
    c = parse_note(TORU)
    segs = plan_card(c, normalize({"word_from_kana": True}))
    assert [s.text for s in segs if isinstance(s, Say)][0] == "とる"


def test_query_and_show_name():
    assert build_query(["A::B"], "recent", 3) == '(deck:"A::B") added:3'
    assert build_query(["A", "C"], "due") == '(deck:"A" OR deck:"C") is:due'
    assert show_name(["CrunchyRolls::Yomi no Sagai::Nouns"]) == "Yomi no Sagai"
    assert show_name(["Yotube Video::ウマ友 - ゴールドシップ"]) == "ウマ友 - ゴールドシップ"
    assert show_name(["CrunchyRolls::Yomi no Sagai", "Yotube Video::x"]) == "mixed"
