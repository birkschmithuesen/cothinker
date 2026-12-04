// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
function cssVar(name, fallback) {
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return value || fallback;
}

export const BG_COLOR = cssVar("--bg", "#000000");
export const SEPARATOR_COLOR = cssVar("--separator-color", "#333333");
export const RING_COLOR = cssVar("--ring-color", "#C9A227");
const RING_WIDTH = cssVar("--ring-width", "3");
export const LABEL_COLOR = cssVar("--label-color", "#FFFFFF");
const LABEL_FONT = cssVar("--label-font", "Georgia, \"Times New Roman\", serif");
const LABEL_OUTLINE_WIDTH = cssVar("--label-outline-width", "3");
export const LABEL_OUTLINE_COLOR = cssVar("--label-outline-color", "#000000");
const EDGE_COLOR = cssVar("--edge-color", "#858585");
const EDGE_OPACITY = cssVar("--edge-opacity", "0.75");
const TERM_OWN_COLOR = cssVar("--term-own-color", LABEL_COLOR);
const TERM_SHARED_COLOR = cssVar("--term-shared-color", "#D62828");
const EDGE_OWN_COLOR = cssVar("--edge-own-color", EDGE_COLOR);
const EDGE_SHARED_COLOR = cssVar("--edge-shared-color", "#1D4E9C");
export const QUOTE_COLOR = cssVar("--quote-color", "#F4C300");
const TERM_FEEDBACK_COLOR = cssVar("--term-feedback-color", "#E0A050");
const EDGE_CONTRAST_COLOR = cssVar("--edge-contrast-color", "#FF6B35");
const THEME_ANCHOR_COLOR = cssVar("--theme-anchor-color", RING_COLOR);
const EDGE_THEME_MEMBER_COLOR = cssVar("--edge-theme-member-color", EDGE_COLOR);
const EDGE_THEME_MEMBER_OPACITY = cssVar("--edge-theme-member-opacity", "0.6");
const EDGE_THEME_MEMBER_WIDTH = cssVar("--edge-theme-member-width", "3");
export const EDGE_THEME_MEMBER_WIDTH_PX = Number(EDGE_THEME_MEMBER_WIDTH);
export const EDGE_THEME_MEMBER_OPACITY_DEFAULT = Number(EDGE_THEME_MEMBER_OPACITY);
const EDGE_THEME_CONTRAST_COLOR = cssVar("--edge-theme-contrast-color", EDGE_CONTRAST_COLOR);
const EDGE_THEME_CONTRAST_STYLE = cssVar("--edge-theme-contrast-style", "dashed");
const EDGE_THEME_CONTRAST_WIDTH = cssVar("--edge-theme-contrast-width", "3");
const THEME_LABEL_FONT = cssVar("--theme-label-font", "\"Unbounded\", sans-serif");
const THEME_LABEL_FONT_WEIGHT = cssVar("--theme-label-font-weight", "800");
export const PERSON_COLOR = cssVar("--person-color", "#999999");
export const SKY_COLOR = cssVar("--sky-color", "#6fa8ff");
// The idle "breathing" scale's amplitude (spec §6.1) -- not a colour/font
// choice, so not read from wall-theme.css like the constants above.
const IDLE_SCALE_AMPLITUDE = 0.08;

export const WALL_THEME = {
  nodeStyle: [
    // The group point: KG's person disc without a portrait -- a plain white
    // fill with the ring accent as its border (KG projection.js:83-86).
    {
      selector: "node.group",
      style: {
        "background-color": LABEL_COLOR,
        "border-width": RING_WIDTH,
        "border-color": RING_COLOR,
        label: "data(label)",
        color: LABEL_COLOR,
        "font-family": LABEL_FONT,
        "text-valign": "bottom",
        "text-margin-y": 12,
        "text-outline-width": LABEL_OUTLINE_WIDTH,
        "text-outline-color": LABEL_OUTLINE_COLOR,
      },
    },
    // Own term: unmarked (Bauhaus colours mark, they don't recolour
    // everything -- theme-e's own rule, kept here for the same reason).
    {
      selector: "node.term",
      style: {
        "background-color": TERM_OWN_COLOR,
        label: "data(label)",
        color: TERM_OWN_COLOR,
        "font-family": LABEL_FONT,
        "text-valign": "bottom",
        "text-margin-y": 6,
        "text-outline-width": LABEL_OUTLINE_WIDTH,
        "text-outline-color": LABEL_OUTLINE_COLOR,
      },
    },
    // Shared term: the convergence signal, RED (wall-theme.css's own comment
    // has the full three-colour assignment).
    {
      selector: "node.term-shared",
      style: { "background-color": TERM_SHARED_COLOR, color: TERM_SHARED_COLOR },
    },
    {
      selector: "node.term-new",
      style: { opacity: 0 },
    },
    {
      selector: "node.term-feedback",
      style: {
        "background-color": TERM_FEEDBACK_COLOR,
        label: "data(label)",
        color: TERM_FEEDBACK_COLOR,
        "font-family": LABEL_FONT,
        "text-valign": "bottom",
        "text-margin-y": 6,
        "text-outline-width": LABEL_OUTLINE_WIDTH,
        "text-outline-color": LABEL_OUTLINE_COLOR,
      },
    },
    {
      selector: "edge.edge-feedback-link",
      style: { "line-color": TERM_FEEDBACK_COLOR, width: 1.5, "curve-style": "straight" },
    },
    {
      selector: "node.theme-anchor",
      style: {
        "background-color": THEME_ANCHOR_COLOR,
        width: 16,
        height: 16,
        label: "data(label)",
        color: THEME_ANCHOR_COLOR,
        "font-family": THEME_LABEL_FONT,
        "font-weight": THEME_LABEL_FONT_WEIGHT,
        "text-valign": "top",
        "text-margin-y": -6,
        "text-outline-width": LABEL_OUTLINE_WIDTH,
        "text-outline-color": LABEL_OUTLINE_COLOR,
      },
    },
    // A ghost is a seamless copy (spec §7.2: "no visible cut at any x") -- it
    // keeps whatever class (group/term-own/term-shared) it mirrors and gets
    // no visual treatment of its own.
  ],
  edgeStyle: [
    {
      selector: "edge",
      style: {
        width: 1,
        "curve-style": "bezier",
        "target-arrow-shape": "none",
      },
    },
    // An own term's edge is its stem to its own group -- not yet a "link" in
    // the convergence sense, so it stays the neutral grey.
    {
      selector: "edge.edge-own",
      style: { "line-color": EDGE_OWN_COLOR, opacity: EDGE_OPACITY },
    },
    {
      selector: "edge.edge-shared",
      style: { "line-color": EDGE_SHARED_COLOR, opacity: EDGE_OPACITY },
    },
    {
      selector: "edge.edge-theme-member",
      style: { "line-color": EDGE_THEME_MEMBER_COLOR, opacity: EDGE_THEME_MEMBER_OPACITY,
               "line-style": "solid", width: EDGE_THEME_MEMBER_WIDTH },
    },
    {
      selector: "edge.edge-theme-contrast",
      style: { "line-color": EDGE_THEME_CONTRAST_COLOR, opacity: EDGE_OPACITY,
               "line-style": EDGE_THEME_CONTRAST_STYLE, width: EDGE_THEME_CONTRAST_WIDTH },
    },
  ],
  idle(node, phase) {
    const scale = 1 - IDLE_SCALE_AMPLITUDE * (1 - Math.sin(phase)) / 2;
    node.style("width", 48 * scale);
    node.style("height", 48 * scale);
  },
  // Called once when a quote launches at its group's point (the pulse, §6.5).
  onQuoteLaunch(groupNode) {
    groupNode.style("background-color", LABEL_COLOR);
  },
  quoteStyle: {
    color: QUOTE_COLOR,
    fontFamily: LABEL_FONT,
  },
};
