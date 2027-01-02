---
name: Pipeline Factory
description: Near-white pages, black text and thin borders, with one pale tint for each step of a pipeline.
colors:
  ground: "#FCFCFC"
  panel: "#FFFFFF"
  surface: "#F5F5F5"
  border: "rgb(10 10 10 / 0.1)"
  ink: "#171717"
  quiet: "#6B6B6B"
  ingest-fill: "#EAF1FD"
  ingest-border: "#CFDFF7"
  ingest-text: "#163F6B"
  ingest-quiet: "#4A6A8F"
  ingest-mark: "#2F6DB5"
  transform-fill: "#FCEBE1"
  transform-border: "#F2D2BF"
  transform-text: "#5D2A1A"
  transform-quiet: "#8A5A48"
  transform-mark: "#B5603C"
  export-fill: "#F0ECFB"
  export-border: "#DAD1F3"
  export-text: "#40307A"
  export-quiet: "#6A5C99"
  export-mark: "#7A5FC4"
  human-fill: "#E6F4E9"
  human-border: "#C5E3CC"
  human-text: "#1C4A2C"
  human-quiet: "#48704F"
  human-mark: "#3F8A57"
  status-pass: "#15803D"
  status-attention: "#B45309"
  status-fail: "#B91C1C"
typography:
  hero:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "48px"
    fontWeight: 500
    lineHeight: "48px"
    letterSpacing: "-1.2px"
  section-headline:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "36px"
    fontWeight: 500
    lineHeight: "40px"
    letterSpacing: "-0.9px"
  page-title:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "28px"
    fontWeight: 500
    lineHeight: "36px"
    letterSpacing: "-0.5px"
  section-title:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "18px"
    fontWeight: 500
    lineHeight: "28px"
  metric-value:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "28px"
    fontWeight: 500
    lineHeight: "32px"
    letterSpacing: "-0.5px"
    fontFeature: "'tnum' 1"
  body:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: "24px"
  body-app:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: "20px"
  code:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace"
rounded:
  control: "8px"
  card: "12px"
spacing:
  card-gap: "16px"
  card-padding: "20px"
  card-padding-wide: "24px"
  section-app: "48px"
  section-overview: "96px"
components:
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.panel}"
    rounded: "{rounded.control}"
  button-secondary:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
  button-secondary-hover:
    backgroundColor: "{colors.surface}"
  metric-card-ingest:
    backgroundColor: "{colors.ingest-fill}"
    textColor: "{colors.ingest-text}"
    rounded: "{rounded.card}"
    padding: "{spacing.card-padding}"
  metric-card-transform:
    backgroundColor: "{colors.transform-fill}"
    textColor: "{colors.transform-text}"
    rounded: "{rounded.card}"
    padding: "{spacing.card-padding}"
  metric-card-export:
    backgroundColor: "{colors.export-fill}"
    textColor: "{colors.export-text}"
    rounded: "{rounded.card}"
    padding: "{spacing.card-padding}"
  record-card:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    rounded: "{rounded.card}"
    padding: "{spacing.card-padding}"
  sidebar-item-current:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
---

# Design System: Pipeline Factory

## Overview

Pipeline Factory looks like a well-made report: near-white pages, black text, thin borders and lots of space. Color is rare and always means something. The design works first for a hiring manager who is skimming, so headings are clear, key numbers come first and decoration is minimal.

[Evidence](https://evidence.dev/) is the main reference. When this file doesn't cover something, follow Evidence's look, but not its sales-page layout. The tinted metric cards come from [Steep](https://steep.app/), without its serif headlines, line illustrations or large soft corners. Full-width visuals come from [Wattenberger 2019](https://2019.wattenberger.com/).

**Key characteristics:**
- Near-white pages with white panels and 1px borders
- One sans family at medium weight, with large headlines on the main page
- Three pale tints, one each for ingest, transform and export
- Ink, not a brand color, for buttons, links and focus rings
- Flat pages, still apart from the main page's scroll motion; light only

## Colors

A neutral base, with three tints that identify the steps of a pipeline.

### Neutral

- **Ground:** page background.
- **Panel:** cards, tables and panels.
- **Surface:** hover, the selected menu item and code.
- **Border:** all thin borders on white or near-white.
- **Ink:** text, main buttons, links, the current tab and focus rings. Links in running text are underlined.
- **Quiet:** secondary text.

### Types

Each type has a fill, border, text, quiet text and chart mark color.

- **Ingest:** blue.
- **Transform:** peach.
- **Export:** violet.

A pipeline contains all three, so its icon has none of their tints. It is a database in the human scope's green, on a green tile on cards. In the sidebar it has no color, like the other icons there.

Use tints on metric cards, data flow nodes and the first series in a chart. Do not tint page backgrounds, the sidebar, tables, docs or buttons. The mark colors are for chart shapes and icons, not text.

### Review scope

The review scope graphic in Development process colors by who does the work, not by type.

- **Human scope:** light green, also used for the pipeline icon on cards. **AI scope:** the ingest blue. In this graphic, blue means AI, not ingest, and green does not mean pass or pipeline.
- Always with the label and icon, so color never carries the meaning alone.

### Status

- **Pass**, **needs attention** and **fail** are for text and small icons, never card fills.
- Always include a word, such as "missed".
- On a tinted card, color only the status icon and set the word in that type's text color. The pass and attention colors fall just below 4.5:1 on the tints.

### Named Rules

**The One Type Rule.** Something about one step uses only that step's tint. The tints appear together only where steps are shown together, such as the data flow graph. The review scope graphic is the exception (see Review scope).

**The Never Color Alone Rule.** Every tint or status color comes with a name, word or icon that says the same thing.

## Typography

**Font:** Inter for headings and text, self-hosted by the app. **Code:** the system monospace font, for code, paths and commit facts only.

### Hierarchy

- **Hero:** the main page's main headline.
- **Section headline:** section headings on the main page.
- **Page title:** the title of each working page in the app.
- **Section title:** headings within a working page.
- **Metric value:** the large number on a metric card, in tabular figures.
- **Body:** running text on the main page.
- **Body app:** text, tables and controls on working pages.

### Named Rules

**The Medium Weight Rule.** Headlines are weight 500, never bolder. Size and space create the hierarchy.

**The Ink Headline Rule.** Headlines of every size are ink only.

## Layout

- **App structure:** one scrolling main page, plus a page for each pipeline.
- **Sidebar:** links to the main page's sections: Overview, then Library with Pipelines indented under it. Library is only a menu group: it opens Pipelines and is never highlighted. A pipeline's page highlights Pipelines. Narrow screens use a top bar without Library, whose links scroll sideways when they don't fit.
- **Lists:** record cards in a grid, as a section of the main page.
- **Detail pages:** the name, its purpose, and "Work in progress" if it is, then a secondary "View on GitHub" button with the GitHub icon, which opens the pipeline's folder on the public repo's `main` branch in a new tab. Then the tabs.
- **Spacing:** 16px between cards, 20 to 24px inside them, 48px between sections on working pages, and at least 96px between sections on the main page.

**Main page.** The app's landing page, top to bottom:
1. Overview: the name as the headline, with a description of one short sentence. The tone is plain and matter-of-fact, not a sales pitch.
2. The overview graphic: an animated factory (see Overview graphic). It is 70% of the content column's width and never under 576px, and full width below 1024px.
3. Development process, then How it works, both from the root README. Each has a section title and a short intro.
   - **Development process** is the review scope graphic: one Pipeline frame, holding a green Human scope box and a blue AI scope box, always labelled. Human scope has solid dots, with hollow dots for the parts of the README, and AI scope has hollow dots. It says the same as `docs/images/human-vs-ai-scope.svg`: change both together. It is 80% of the content column's width, and full width on phones. The two scopes sit side by side, and stack where the frame is under 384px.
   - **How it works** is plain text in a 560px column, never in the first person. First the two challenges of data pipelines, each a short title and a sentence, then how the process answers them. Then five numbered steps down a thin vertical line, each a title that says whether a human or AI does it, one sentence, then three short bullets underneath. No cards or columns.
   - **Indent:** headings and intros start at the column's left edge. The two graphics, the challenges and the steps share one left edge, 40px in from it. For the factory that is the island's left edge, not the canvas's. On tablets the review scope graphic, challenges and steps are 32px in, and on phones nothing is indented.
4. Pipelines, a grid of record cards.

## Elevation & Depth

Flat. Borders and small changes in background separate things. Cards have no shadow. Only things that float, such as menus and tooltips, have a light shadow.

**Motion:** on the main page, the review scope graphic and the How it works steps arrive one by one as the reader scrolls. Each part moves 20px or less and fades in, tied to scroll position.

- **Review scope graphic:** the frame, the human scope box, its items one by one, then the AI scope. It sits below the factory, so on most windows it builds as the reader scrolls to it, and is complete soon after it enters.
- **Steps:** a thin line beside them fills with ink, and its tip stays near the bottom of the window. As it reaches a step, the step's dot fills, its title and sentence settle, then its bullets arrive one by one.

The overview graphic is the only thing that plays by itself (see Overview graphic). Nothing else on the main page moves. The steps use only ink and neutrals, and the review scope graphic adds only its green and blue. Outside the overview graphic, animate only opacity and transform: no pinned scenes, scroll-jacking or bounce, and never a layout shift. Working pages stay still apart from hover and loading states. Hover changes a border or background color; nothing lifts or grows. Everything shows in its finished state with reduced motion, in print and in browsers without scroll-driven CSS.

## Shapes

- **Corners:** 12px on cards and panels, 8px on inputs, buttons and menu items.
- **Borders:** 1px. Grey on white panels, and the type's border color on tinted cards.

## Components

- **Metric card:** tinted fill and border. A label at the top, a large value, then one line of detail in the type's quiet color.
- **Record card:** one pipeline. White with a grey border, a small icon on a green tile, a name and a short description. At the foot, "Work in progress" while a step that the README plans has no code yet. A finished pipeline shows no status. The border darkens on hover.
- **Table:** no outer box or stripes. Quiet header text, thin lines between rows, and numbers right-aligned in tabular figures.
- **Tabs:** plain text, with an ink underline on the current tab. Detail pages use this order: README (the default, in capitals), Graph, Cost metrics, Integration tests, Data tests, then Unit tests. A tab that doesn't apply is left out, not shown empty or disabled.
- **README tab:** the pipeline's README without its title and header block. A "Proposed by AI, not approved yet" note becomes a grey call-out at the top. Open questions stay visible, with no call-out of their own.
- **Cost metrics tab:** a table with a row for each step, then a total, for 1, 10 and 100 runs. 10 and 100 are labelled as estimates. On phones, each row becomes a short list. Below it, a line says whether it was measured in prd or dev, and when. A failed step, an unknown cost or a missing step is named in words, and then there is no total. "$0.00" and "Unknown" are never mixed up.
- **Integration tests, Data tests and Unit tests tabs:** one table style, with a row for each result and its value in large figures, then the date of the run. Data tests shows how many models have tests, so it never says they passed. Integration tests has one row, for the last run of the whole pipeline in dev: Passed, Failed or Incomplete, and which step is to blame.
- **All four results tabs:** "Not measured yet" is a grey notice, and only for a pipeline with no results. If the results can't be read, the notice says that instead. The run button is at the top right, and only in the app started with `make app`. The cost run asks first.
- **Buttons:** the main action is ink with white text. Others are white with a thin border. One main button per view.
- **Sidebar item:** the current item has a surface background and ink text, with no color.
- **Charts:** the page's type mark color first, then ink, then grey. Light gridlines, and direct labels instead of a legend where they fit.
- **Data flow graph:** in the Graph tab, on a white card. It reads from left to right, and tables of the same step start in the same column. Each node has the name of its step above its own name, and its step's tint. Intermediate tables (`stg` and `int` models) are white with the transform outline, because people don't review them. Sources and destinations are grey. When the graph is too wide, it scrolls sideways before its labels get too small to read, and a line above it says so. The same content is below it as text.
- **Focus:** every interactive element shows a clear ink focus ring.

## Overview graphic

An isometric, cutaway factory on an island, with thin dark outlines, flat fills and a hard shadow. It is one square building, like Workflow Factory's. People work along the left wall, robots along the right side, and the belt snakes between them, so the work visibly goes from human to AI and back: a person defines the intent, robots add ingest and profile the data, a person adds the business rules, robots add transform and export, a person approves, and a truck takes it to `main`. Each side has its own floor color, with "HUMANS" or "AI" lettered on it. The profile is a yellow bar chart that sinks into the README and leaves yellow dots for the open questions, which the person then turns into ticks. It loops, has a pause button, and starts still with reduced motion. The first frame tells the whole story in one picture.

Its five labels match the steps in How it works. When the drawing is under 660px wide, they are shorter, the signs on the back wall show only icons, and the benches have no names.

**Color scheme: Greenhouse.** Deep green and cream, for this graphic only. The three steps keep the colors they have in the rest of the app: the border color on top, the mark color on the dark side, and a mix of the two between them.

| Role | Color |
| --- | --- |
| Outlines and lettering | `#16302B` |
| Trays and shirts | `#4FB898` |
| Ingest | `#CFDFF7`, `#7FA6D6`, `#2F6DB5` |
| Transform | `#F2D2BF`, `#D9997A`, `#B5603C` |
| Export | `#DAD1F3`, `#AA98DC`, `#7A5FC4` |
| Island side and grass | `#2B6E59`, `#CFE3B4` |
| Floor and walls | `#F3E3C3`, `#FFFDF6`, `#F3EEDD` |
| Human side: floor, lettering | `#D5E8C4`, `#3F7F5F` |
| AI side: floor, lettering | `#D3E2EE`, `#4A7396` |
| Road | `#47655F` |
| Robots | `#B5DBC6` |
| Truck bed and hard hats, and profiling | `#F7CD62` |
| Approved | `#2FAE63` |

Solid shapes also have a lighter top and a darker right side. The full palette is at the top of `apps/web/src/pages/home/factoryScene.ts`: change both together.

## Do's and Don'ts

### Do:

- **Do** put the key numbers near the top of the page.
- **Do** use the same tint for a type everywhere it appears, except in the review scope graphic.
- **Do** show missing or missed results plainly, with a word.
- **Do** keep all text at 4.5:1 contrast or better.

### Don't:

- **Don't** use indigo, or any type tint, for buttons, links or navigation.
- **Don't** use gradients anywhere in the app.
- **Don't** use shadows on cards, or hover effects that lift or grow.
- **Don't** use serif headlines, extra-bold type or decorative illustrations. The overview graphic is the one illustration.
- **Don't** add a dark theme.

## Starting values to check

These should be checked on real pages, then adjusted here:

- The three type hues and the neutral colors
- Status colors
- Page title, section title, metric value and body text sizes
- Corner sizes and spacing
- The main page's layout
