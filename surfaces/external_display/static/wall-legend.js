// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.

export const LEGEND_ITEM_IDS = ["said", "weight", "theme", "contrast", "feedback", "speaker"];

export const LEGEND_TEXT = {
  said: "what you said",
  weight: "bigger = said more often",
  theme: "Theme – what belongs together",
  contrast: "far apart = different views",
  feedback: "the room's feedback",
  speaker: "someone who spoke",
};

export function visibleLegendItems(flags) {
  if (!flags || !flags.started || flags.transition) return [];
  const items = ["said", "weight"];
  if (flags.theme) items.push("theme");
  if (flags.contrast) items.push("contrast");
  if (flags.feedback) items.push("feedback");
  if (flags.speaker) items.push("speaker");
  return items;
}
