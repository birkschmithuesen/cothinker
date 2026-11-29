// CoThinker — phone: pure font-shrink math for "every phase fits one screen without
// scrolling".
// Same linear-scale-then-clamp idea as wall-hint-fit.js's fitHintFontPx -- own module for the
// same reason that one is split out of wall.js: table.js's own top-level code needs a real
// document and crashes under plain node, but this scaling math is pure and needs to run for
// real here, not just be read as text.
//
// By HEIGHT, not width (wall-hint-fit.js's own axis) -- `#page-scroll` is the one container
// that actually scrolls on the phone (html/body are a locked 100% shell) -- and by a SCALE FACTOR, not an absolute px size,
// because the phone's entire type scale already runs off one `--scale` custom property
// (the stylesheet: `font: calc(20px * var(--scale))/1.45...` on every sized element), so one
// JS-set override on `--scale` shrinks the whole visible phase together, not just one line.
// Never scales UP past `nominalScale` (there is no "too much room" case here, same as the
// wall's quote ring/hint line); a non-positive/unknown measured height (e.g. before layout)
// is treated as already fitting, never a crash or a NaN size.
export function fitPhoneScale(measuredHeightAtNominal, nominalScale, minScale, maxHeightPx) {
  if (!(measuredHeightAtNominal > 0) || measuredHeightAtNominal <= maxHeightPx) return nominalScale;
  const scaled = nominalScale * (maxHeightPx / measuredHeightAtNominal);
  return Math.max(minScale, scaled);
}
