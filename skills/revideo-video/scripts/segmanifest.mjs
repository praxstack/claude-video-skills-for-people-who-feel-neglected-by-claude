// segmanifest.mjs: check a resumed segment manifest before trusting it.
// A segmented render writes build/segments/manifest.json and, on a re-run with the same key, resumes from it. The
// manifest names the files segments are written to and that ffmpeg concatenates, so a tampered or corrupt one could
// redirect those writes and reads. Only the names the renderer itself derives (seg_0000.mp4, seg_0001.mp4, ...), in
// order, with sane frame ranges, are accepted; anything else means start the segments over.

export const segName = (i) => `seg_${String(i).padStart(4, '0')}.mp4`;

/** true when `m` is a manifest the renderer could have written for frames `start` to `nframes`: every segment
 *  in order, each starting where the one before ended, together covering the whole range with no gap. */
export function manifestOk(m, nframes, start = 0) {
  return !!m && Array.isArray(m.segments) && m.segments.length > 0 && m.segments.every((s, i) =>
    !!s && s.i === i && s.file === segName(i) && Number.isInteger(s.a) && Number.isInteger(s.b)
    && s.a === (i === 0 ? start : m.segments[i - 1].b) && s.b > s.a && s.b <= nframes && typeof s.done === 'boolean')
    && m.segments[m.segments.length - 1].b === nframes;
}

/** one line of an ffmpeg concat list; a ' in the path is written as '\'' (the list format's own escape). */
export const concatLine = (p) => `file '${p.replace(/'/g, "'\\''")}'`;
