import { describe, expect, it } from "vitest";
import { strToU8, zipSync } from "fflate";
import { bundleArchive } from "./bundleZip";

const picture = new Uint8Array([0x52, 0x49, 0x46, 0x46, 1, 2, 3]);
const clip = new Uint8Array([0x4f, 0x67, 0x67, 0x53, 4, 5]);

describe("reading a bundle's archive", () => {
  it("keeps a story's pictures and passages as bytes and its story.yaml as text", () => {
    const archive = bundleArchive("acervo-es.zip", zipSync({
      "stories/es/el-mercado/story.yaml": strToU8("title: El mercado\n"),
      "stories/es/el-mercado/part-1.webp": picture,
      "stories/es/el-mercado/part-1-1.ogg": clip
    }));
    expect(archive.files.map((file) => file.path)).toEqual(["stories/es/el-mercado/story.yaml"]);
    expect([...archive.storyMedia.keys()].sort())
      .toEqual(["stories/es/el-mercado/part-1-1.ogg", "stories/es/el-mercado/part-1.webp"]);
    expect(archive.storyMedia.get("stories/es/el-mercado/part-1.webp")).toEqual(picture);
  });

  it("keeps a loop's track as bytes and its .yaml as text", () => {
    const track = new Uint8Array([0x49, 0x44, 0x33, 7]);
    const archive = bundleArchive("acervo-es.zip", zipSync({
      "loops/es/comer-beber.yaml": strToU8("format: classic\n"),
      "loops/es/comer-beber.mp3": track
    }));
    expect(archive.files.map((file) => file.path)).toEqual(["loops/es/comer-beber.yaml"]);
    expect([...archive.loopTracks.entries()]).toEqual([["loops/es/comer-beber.mp3", track]]);
  });

  it("keeps pictures and clips as bytes and everything else as text", () => {
    const archive = bundleArchive("acervo-es.zip", zipSync({
      "acervo.yaml": strToU8("format: acervo-export/1\n"),
      "es/picar.yaml": strToU8("headword: picar\n"),
      "media/es/picar-1.webp": picture,
      "audio/es/picar/headword.ogg": clip,
      "audio/es/picar/clips.yaml": strToU8("- file: headword.ogg\n")
    }));
    expect(archive.files.map((file) => file.path).sort())
      .toEqual(["acervo.yaml", "audio/es/picar/clips.yaml", "es/picar.yaml"]);
    expect([...archive.pictures.keys()]).toEqual(["media/es/picar-1.webp"]);
    expect([...archive.recordings.keys()]).toEqual(["audio/es/picar/headword.ogg"]);
  });

  it("reads names a Mac's archiver wrote as UTF-8 without saying so", () => {
    const names = ["media/ja/兄-1.webp", "media/es/café-1.webp", "media/es/picar-1.webp"];
    const zip = zipSync(Object.fromEntries(names.map((name) => [name, picture])));
    const said = [...bundleArchive("a.zip", zip).pictures.keys()];
    // The flag is bit 11 of a field that is 8 bytes into each entry of the zip's directory.
    for (let at = 0; at < zip.length - 9; at += 1) {
      if (zip[at] === 0x50 && zip[at + 1] === 0x4b && zip[at + 2] === 1 && zip[at + 3] === 2) zip[at + 9] &= ~0x08;
    }
    expect(said).toEqual(names);
    expect([...bundleArchive("a.zip", zip).pictures.keys()]).toEqual(names);
  });

  it("keeps the pictures of a bundle zipped again inside a folder", () => {
    const archive = bundleArchive("again.zip", zipSync({
      "acervo-es/acervo.yaml": strToU8("format: acervo-export/1\n"),
      "acervo-es/media/es/picar-1.webp": picture,
      "acervo-es/audio/es/picar/headword.ogg": clip,
      "__MACOSX/acervo-es/._acervo.yaml": strToU8("noise")
    }));
    expect(archive.files.map((file) => file.path)).toEqual(["acervo-es/acervo.yaml"]);
    expect(archive.pictures.get("acervo-es/media/es/picar-1.webp")).toEqual(picture);
    expect(archive.recordings.size).toBe(1);
  });

  it("reads a lone YAML file as one word document", () => {
    const archive = bundleArchive("picar.yaml", strToU8("headword: picar\n"));
    expect(archive.files).toEqual([{ path: "picar.yaml", text: "headword: picar\n" }]);
  });

  it("keeps file names in any script", () => {
    const archive = bundleArchive("ko.zip", zipSync({ "ko/약하다.yaml": strToU8("headword: 약하다\n") }));
    expect(archive.files[0].path).toBe("ko/약하다.yaml");
  });
});
