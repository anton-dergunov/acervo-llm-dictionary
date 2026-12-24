import { describe, expect, it } from "vitest";
import { arabicReading } from "./arabicReading";
import { computedReading, plainLetters, readingOf } from "./computedReading";
import { hebrewReading } from "./hebrewReading";
import { hindiReading } from "./hindiReading";
import { koreanReading } from "./koreanReading";
import { persianReading } from "./persianReading";
import { thaiReading } from "./thaiReading";

describe("arabicReading", () => {
  it.each([
    ["كِتَاب", "kitāb"], ["كُتَّاب", "kuttāb"], ["مَدْرَسَة", "madrasa"], ["مُسْتَشْفَى", "mustašfā"], ["آسِف", "ʔāsif"],
    ["شُكْرًا", "šukran"], ["سِكِّين", "sikkīn"], ["عَدُوّ", "ʕaduww"], ["مِرْآة", "mirʔāh"], ["وَالِدَان", "wālidān"]
  ])("spells %s as %s", (word, reading) => expect(arabicReading(word)).toBe(reading));

  it("joins the article, turning its l into a sun letter", () => {
    expect(arabicReading("البِلَاد")).toBe("al-bilād");
    expect(arabicReading("السَّلَامَة")).toBe("as-salāma");
    expect(arabicReading("بِالفِعْل")).toBe("bi-l-fiʕl");
    expect(arabicReading("أُعْجِبَ بِـ")).toBe("ʔuʕjiba bi-");
  });

  it("opens a word on the vowel an alif without a hamza carries", () => {
    expect(arabicReading("اسْم")).toBe("ism");
    expect(arabicReading("اتَّصَلَ")).toBe("ittaṣala");
    expect(arabicReading("الْتَقَى")).toBe("iltaqā");
    // اُكْتُبْ is `uktub`: before a `u` it may be either.
    expect(arabicReading("اكْتُبْ")).toBeNull();
  });

  it("asks the transcription whether a phrase's ة is said", () => {
    expect(arabicReading("غُرْفَة نَوْم", "/ˈɣur.fat nawm/")).toBe("ḡurfat nawm");
    expect(arabicReading("حَدِيقَة عَامَّة", "/ħa.diː.qa ʕaːm.ma/")).toBe("ḥadīqa ʕāmma");
    expect(arabicReading("غُرْفَة نَوْم")).toBeNull();
  });

  it("says nothing of a word that leaves a vowel out", () => {
    expect(arabicReading("كتاب")).toBeNull();
    expect(arabicReading("مدرسة")).toBeNull();
    // Said `lākin` and `hāḏā`, with an ā the spelling hides.
    expect(arabicReading("لَكِنْ")).toBeNull();
    expect(arabicReading("هَذَا")).toBeNull();
    expect(arabicReading("هٰذَا")).toBe("hāḏā");
    expect(arabicReading("TV")).toBeNull();
  });
});

describe("persianReading", () => {
  it.each([
    ["کتاب", "/keˈtɒːb/", "ketâb"], ["کتاب", "[kʰʲe.t̪ʰɒ́ːb̥]", "ketâb"], ["چشم", "/t͡ʃæʃm/", "čašm"], ["جنگل", "/dʒæŋˈɡæl/", "jangal"],
    ["خیابان", "/xijɒːˈbɒːn/", "xiyâbân"], ["بعد", "/bæʔd/", "ba'd"], ["آب", "/ʔɒːb/", "âb"], ["کوتاه", "[kʰuː.t̪ʰɒːʱ]", "kutâh"],
    ["دوست داشتن", "/duːst dɒːʃˈtæn/", "dust dâštan"], ["انفجار", "[ʔeɱ.fe.d͡ʒɒ́ːɹ]", "enfejâr"], ["محجبه", "[mo.ɦæd.d͡ʒæ.bé]", "mohajjabe"], ["صبح", "/sobħ/", "sobh"]
  ])("spells %s %s as %s", (word, ipa, reading) => expect(persianReading(word, ipa)).toBe(reading));

  it("tells ق, غ and خ apart by the spelling, since the sounds run together", () => {
    expect(persianReading("قلم", "/ɢæˈlæm/")).toBe("qalam");
    expect(persianReading("غذا", "/ɢæˈzɒː/")).toBe("ġazâ");
    expect(persianReading("وقت", "/væxt/")).toBe("vaqt");
    expect(persianReading("نقاش", "/næqˈqɒːʃ/")).toBe("naqqâš");
  });

  it("says nothing without a transcription, or for one with a sound Iran's Persian has not", () => {
    expect(persianReading("کتاب", null)).toBeNull();
    expect(persianReading("کتاب", "[kʰɪ.t̪ʰɑ́ːb]")).toBeNull();
    expect(persianReading("کتاب", "/qeˈtɒːb/")).toBeNull();
  });
});

describe("hebrewReading", () => {
  it.each([
    ["/ʃaˈlom/", "shalóm"], ["/ˈsefeʁ/", "séfer"], ["/ˈba.jit/ [ˈbɐ.(j)it]", "báyit"], ["/iʃ/", "ish"], ["/ˈlev/", "lev"],
    ["/miʃpaˈχa/", "mishpakhá"], ["/t͡saˈhov/", "tsahóv"], ["/ʔeˈmet/", "emét"], ["/meʔaˈʁa/", "me'ará"], ["/bet ˈsefeʁ/", "bet séfer"], ["/ʁǝˈχov/", "rekhóv"]
  ])("spells %s as %s", (ipa, reading) => expect(hebrewReading(ipa)).toBe(reading));

  it("says nothing without a transcription, or for a biblical one", () => {
    expect(hebrewReading(null)).toBeNull();
    expect(hebrewReading("/ˈjɛ.lɛð/")).toBeNull();
  });
});

describe("koreanReading", () => {
  it.each([
    ["국물", "궁물"], ["같이", "가치"], ["좋다", "조타"], ["읽다", "익따"], ["앉다", "안따"], ["밟다", "밥따"], ["넓다", "널따"],
    ["연락", "열락"], ["대통령", "대통녕"], ["독립", "동닙"], ["축하하다", "추카하다"], ["못하다", "모타다"], ["닫히다", "다치다"],
    ["희망", "히망"], ["가져가다", "가저가다"], ["맛있다", "마싣따"], ["맛없다", "마덥따"], ["없다", "업따"], ["싫어하다", "시러하다"],
    ["닭고기", "닥꼬기"], ["읽기", "일끼"], ["일요일", "이료일"], ["필요하다", "피료하다"], ["번역", "버녁"], ["첫인상", "처딘상"],
    ["키가 작다", "키가 작따"]
  ])("says %s as %s", (word, reading) => expect(koreanReading(word)).toBe(reading));

  it("says nothing of a word said as it is spelled", () => {
    for (const word of ["가게", "나무", "선생님", "영양"]) expect(koreanReading(word)).toBeNull();
  });

  it("says nothing where a compound may add a ㄴ or tense a consonant", () => {
    for (const word of ["담요", "식용유", "두통약", "꽃잎", "맨입", "생산량", "달빛", "맞춤법", "설득하다"]) {
      expect(koreanReading(word)).toBeNull();
    }
  });

  it("tenses a verb's ending after its own ㄴ or ㅁ, and not a noun's", () => {
    expect(koreanReading("신다", true)).toBe("신따");
    expect(koreanReading("젊다", true)).toBe("점따");
    expect(koreanReading("판다")).toBeNull();
  });

  it("leaves a word that is not all Hangul alone", () => {
    expect(koreanReading("PC방")).toBeNull();
    expect(koreanReading("")).toBeNull();
  });
});

describe("thaiReading", () => {
  it.each([
    ["ขอบคุณ", "/kʰɔ̀ːp.kʰun/", "kɔ̀ɔp-kun"], ["ข้าว", "/kʰâːw/", "kâao"], ["เที่ยว", "/tʰîaw/", "tîao"], ["ป่วย", "/pùaj/", "bpùai"],
    ["ตื่น", "/tɯ̀ːn/", "dtʉ̀ʉn"], ["นิ้วมือ", "/níw.mɯː/", "níu-mʉʉ"], ["เจอ", "/tɕɤː/", "jəə"], ["งาน", "/ŋaːn/", "ngaan"]
  ])("rewrites %s", (word, ipa, reading) => expect(thaiReading(word, ipa)).toBe(reading));

  it("reads tones as letters, as accents, and as both where they agree", () => {
    expect(thaiReading("ตอนนี้", "/tɔːn˧.niː˦˥/")).toBe("dtɔɔn-níi");
    expect(thaiReading("ตอนนี้", "/tɔːn.níː/")).toBe("dtɔɔn-níi");
    expect(thaiReading("ห้องน้ำ", "/hɔ̂ŋ˥˩.náːm˦˥/")).toBe("hɔ̂ng-náam");
    expect(thaiReading("ห้องน้ำ", "/hɔ̂ŋ˦˥.náːm˦˥/")).toBeNull();
  });

  it("says nothing where the transcription left a tone out", () => {
    // A short syllable is never mid; a tone mark in the spelling is never mid; nor is ส unmarked.
    expect(thaiReading("กระจก", "/kra.tɕòk/")).toBeNull();
    expect(thaiReading("ข้าว", "/kʰaːw/")).toBeNull();
    expect(thaiReading("สอง", "/sɔːŋ/")).toBeNull();
    expect(thaiReading("งาน", null)).toBeNull();
    expect(thaiReading("สีฟ้า", "/siː˧˩.faː˦˥/")).toBeNull();
  });
});

describe("hindiReading", () => {
  it.each([
    ["कमरा", "/kəm.ɾɑː/", "kamrā"], ["समझना", "/sə.mədʒʱ.nɑː/", "samajhnā"], ["घर", "/ɡʱəɾ/", "ghar"], ["कृपया", "/kɾɪpəjaː/", "kŕpayā"],
    ["बड़ा", "/bə.ɽɑː/", "baṛā"], ["ज्ञान", "/ɡjɑːn/", "gyān"], ["लिए", "/lɪ.jeː/", "lie"], ["आइसक्रीम", "/aːɪs.kɾiːm/", "āiskrīm"]
  ])("reads %s with %s", (word, ipa, reading) => expect(hindiReading(word, ipa)).toBe(reading));

  it("reads a nasal sign as the transcription says it", () => {
    expect(hindiReading("उँगली", "/ʊŋɡliː/")).toBe("uṅglī");
    expect(hindiReading("हँसना", "/ɦə̃s.nɑː/")).toBe("hãsnā");
    expect(hindiReading("मैं", "/mɛ̃ː/")).toBe("maĩ");
  });

  it("goes word by word, and reads a phrase transcribed as one word", () => {
    expect(hindiReading("ले जाना", "/leː dʒɑː.nɑː/")).toBe("le jānā");
    expect(hindiReading("टी-शर्ट", "/ˈʈiː.ʃəɾʈ/")).toBe("ṭī-śarṭ");
  });

  it("says nothing when the two do not line up", () => {
    expect(hindiReading("कमरा", "/kɑː/")).toBeNull();
    expect(hindiReading("कमरा", null)).toBeNull();
    expect(hindiReading("TV", "/ʈiːʋiː/")).toBeNull();
  });
});

describe("readingOf", () => {
  it("shows a stored reading before a worked-out one, and none in another language", () => {
    expect(readingOf({ language: "ko-KR", headword: "국물" })).toBe("궁물");
    expect(readingOf({ language: "ko-KR", headword: "국물", reading: "궁물!" })).toBe("궁물!");
    expect(readingOf({ language: "es", headword: "casa" })).toBeNull();
    expect(computedReading({ language: "ko", headword: "신다", lemma: "신다", pos: "verb" })).toBe("신따");
  });

  it("is typed without its marks", () => {
    expect(plainLetters("kɔ̀ɔp-kun")).toEqual(["koop-kun", "koop kun", "koopkun"]);
    expect(plainLetters("ʕāʔila")[0]).toBe("aila");
    expect(plainLetters("češm")).toEqual(expect.arrayContaining(["cesm", "cheshm"]));
    expect(plainLetters("me'ará")).toContain("meara");
  });
});
