"""Design tokens and the one stylesheet.

The direction is named after the team, because the name is the product's
argument. A void is what this system returns when the guidelines are silent:
not a hedge, not a plausible paragraph, nothing. So the page is built around an
absence you can see - a dark band at the top whose aperture mark is deliberately
open, a refusal rendered in that same dark rather than as a grey error box, and
a floor tick on every score bar that a passage can visibly fall short of.

Three earlier passes are recorded so nobody re-treads them. Ink-on-paper with a
serif display read as a document rather than an instrument. An all-light page
with teal cards read as a dashboard and left the refusal nowhere to live. A dark
UI throughout tested badly on a projector, which is where this is judged.

What is here: a cool slate page carrying white cards, one dark band that the
statistics overlap, and colour used as state rather than decoration - teal for
evidence held, amber for evidence thin, clay for refused. Only the aperture and
the eyebrow rule take the luminous mint, and only on the dark.

Type does three jobs. Archivo, set wide, for display: a grotesque with enough
width to read as an instrument panel rather than a landing page. Public Sans for
prose, the face of the US design system and so the one public health guidance is
already published in. JetBrains Mono for anything the system measured or copied
verbatim - chunk ids, scores, page references, citations. If it is in mono, it
came out of the index rather than out of a model.

Motion is used four times and each time it carries information: the aperture
draws itself on load and then turns slowly, because the system scans a fixed
corpus; stage cells arrive in pipeline order, so the order is seen rather than
described; the stage that is running breathes while the model is actually being
called; and score bars grow from zero, so a bar stopping short of the floor is
something that happens on screen rather than a number to interpret. All of it
stops under prefers-reduced-motion.
"""

FONTS = ("https://fonts.googleapis.com/css2"
         "?family=Archivo:wdth,wght@100..125,400..700"
         "&family=Public+Sans:wght@400;500;600;700"
         "&family=JetBrains+Mono:wght@400;500;600&display=swap")

LIGHT = {
    "page": "#EDF1F3", "card": "#FFFFFF", "rule": "#DAE4E8",
    "ink": "#0B1B24", "ink-soft": "#4C616C", "ink-faint": "#7D949E",
    "pine": "#0B6B60", "pine-deep": "#064B43", "pine-soft": "#DEEFEC",
    "amber": "#8A5A05", "amber-soft": "#FAEEDA",
    "clay": "#A32C22", "clay-soft": "#FBE5E2",
    # Three stops, not one. A single large blur reads as a sticker; a tight
    # contact shadow plus a mid and a wide one is how a surface actually sits
    # on a page.
    "lift": ("0 1px 1px rgba(11,27,36,.04), 0 3px 6px rgba(11,27,36,.05), "
             "0 10px 24px rgba(11,27,36,.06)"),
    "lift-hi": ("0 1px 2px rgba(11,27,36,.06), 0 6px 12px rgba(11,27,36,.08), "
                "0 18px 40px rgba(11,27,36,.12)"),
    # A shadow needs something to fall on, so the light theme has no border and
    # the dark theme has nothing else. One variable, one rule, no second sheet.
    "border": "transparent",
}

#: The dark set is not an inversion. The band, the mark and the refusal keep the
#: exact values they have in the light theme - that is the identity, and it must
#: not shift between themes - so what changes is the ground under them: the page
#: drops to just below the band, cards lift to just above it, and the state
#: tints are re-cut as low-luminance washes rather than pastels, which turn to
#: mud on a dark card. Teal, amber and clay keep their meanings and are lifted
#: in luminance so they still pass as text on the darker card.
DARK = {
    "page": "#04080E", "card": "#0A131C", "rule": "#1B2A36",
    "ink": "#E8F0F3", "ink-soft": "#9DB2BD", "ink-faint": "#6C8592",
    "pine": "#3FBFAC", "pine-deep": "#7BDCC9", "pine-soft": "#0F2E2C",
    "amber": "#E0A340", "amber-soft": "#2C2213",
    "clay": "#E8776B", "clay-soft": "#2E1613",
    # The inset line is the load-bearing part here. On a near-black page a drop
    # shadow falls on nothing, so depth has to come from the lit top edge of
    # the surface itself - the same reason a physical instrument panel has a
    # bevel and not a shadow.
    "lift": ("inset 0 1px 0 rgba(255,255,255,.045), 0 1px 2px rgba(0,0,0,.5), "
             "0 8px 24px rgba(0,0,0,.4)"),
    "lift-hi": ("inset 0 1px 0 rgba(255,255,255,.07), 0 2px 4px rgba(0,0,0,.55), "
                "0 16px 38px rgba(0,0,0,.55)"),
    "border": "#1B2A36",
}


def tokens(dark: bool = False) -> str:
    """The :root block. Everything else in the stylesheet reads these."""
    values = DARK if dark else LIGHT
    body = "".join(f"--cds-{k}:{v};" for k, v in values.items())
    return (":root{" + body +
            "--cds-void:#071019;--cds-void-2:#0D1D2A;--cds-mint:#4FE3C8;"
            # Less rounding in the dark: the surfaces read as instrument
            # panels rather than as app cards, and a 14px radius is the single
            # most recognisable tell of the template both themes are trying not
            # to be. Light keeps the softer corner; the dark theme earns the
            # harder one because it has the borders to hold an edge.
            + ("--cds-r:10px;--cds-r-in:6px;" if dark else "--cds-r:14px;--cds-r-in:9px;") +
            "--cds-display:'Archivo',system-ui,sans-serif;"
            "--cds-body:'Public Sans',system-ui,sans-serif;"
            "--cds-mono:'JetBrains Mono',ui-monospace,monospace;}")


CSS = """


/* ---------- frame ---------- */
.stApp{background:var(--cds-page);}
.block-container{max-width:1380px;padding-top:1.1rem;padding-bottom:4rem;}
html,body,.stApp,.stMarkdown{font-family:var(--cds-body);color:var(--cds-ink);}
.cds-card{background:var(--cds-card);border-radius:var(--cds-r);box-shadow:var(--cds-lift);}

/* ---------- the band ---------- */
.cds-band{position:relative;overflow:hidden;border-radius:var(--cds-r);
  background:linear-gradient(158deg,#071019 0%,#0D1D2A 100%);
  padding:1.85rem 1.8rem 1.95rem;margin-bottom:1.3rem;min-height:264px;}
/* One faint arc behind the type: the same aperture at the scale of the page. */
/* The decorative arc that used to sit here is gone. The trace figure occupies
   the same corner and says something; two arcs in one band is one too many. */

.cds-brand{display:flex;align-items:center;gap:.7rem;margin-bottom:1.15rem;position:relative;}
.cds-mark{width:34px;height:34px;flex:0 0 34px;}
.cds-mark .ring{fill:none;stroke:#4FE3C8;stroke-width:2.4;stroke-linecap:round;
  stroke-dasharray:60 26;transform-origin:50% 50%;
  animation:cds-draw 1s cubic-bezier(.2,.7,.3,1) both, cds-scan 26s linear 1s infinite;}
.cds-mark .core{fill:#4FE3C8;stroke:none;transform-origin:50% 50%;
  animation:cds-core .9s cubic-bezier(.2,.7,.3,1) .35s both;}
@keyframes cds-draw{from{stroke-dashoffset:86;opacity:0;}to{stroke-dashoffset:0;opacity:1;}}
@keyframes cds-scan{to{transform:rotate(360deg);}}
@keyframes cds-core{from{transform:scale(0);opacity:0;}to{transform:scale(1);opacity:1;}}

.cds-team{font-family:var(--cds-display);font-variation-settings:'wdth' 118;
  font-weight:700;font-size:1.3rem;letter-spacing:.02em;color:#FFFFFF;line-height:1;}
.cds-team em{color:#4FE3C8;font-style:normal;}
.cds-team-note{font-family:var(--cds-mono);font-size:.61rem;letter-spacing:.17em;
  text-transform:uppercase;color:rgba(255,255,255,.45);margin-top:.3rem;}

.cds-eyebrow{font-family:var(--cds-mono);font-size:.63rem;letter-spacing:.17em;
  text-transform:uppercase;color:#4FE3C8;margin-bottom:.55rem;
  display:flex;align-items:center;gap:.6rem;}
.cds-eyebrow::after{content:"";flex:1;height:1px;background:rgba(79,227,200,.22);}
.cds-title{font-family:var(--cds-display)!important;font-variation-settings:'wdth' 112;
  font-size:2.45rem;line-height:1.02;font-weight:700;letter-spacing:-.022em;
  margin:0 0 .6rem 0;color:#FFFFFF!important;}
/* The thesis is the hero. Two lines, the second dimmed: the system's promise
   and its limit, in the order it wants to be judged on. */
.cds-thesis{font-family:var(--cds-display)!important;font-variation-settings:'wdth' 108;
  font-size:2.15rem!important;line-height:1.14;font-weight:700;letter-spacing:-.024em;
  color:#FFFFFF!important;margin:0;max-width:19ch;}
.cds-thesis span{color:rgba(255,255,255,.42);}
.cds-scope{font-size:1rem;color:rgba(255,255,255,.72);max-width:64ch;margin:0;line-height:1.58;}
.cds-scope b{color:#FFFFFF;font-weight:600;}
.cds-disclaimer{margin-top:1rem;display:inline-block;font-size:.71rem;font-weight:500;
  font-family:var(--cds-mono);color:rgba(255,255,255,.8);
  border:1px solid rgba(255,255,255,.22);border-radius:999px;padding:.32rem .8rem;}



/* ---------- the point field ----------
   Depth, not sparkle. Three layers of small dots drifting at different speeds
   so the band has parallax instead of being a flat rectangle behind the type.

   What this deliberately is not: twinkling stars. A point that blinks over a
   line of clinical copy pulls the eye off the sentence, and on a projector the
   bright frame of each blink is the only thing that survives the contrast loss.
   So the dots hold a fixed low opacity - the nearest layer at 55%, over a
   near-black band, roughly half the luminance of the dimmed second line of the
   thesis - and only move. The motion is 60 to 150 seconds per
   traverse, slow enough to read as atmosphere rather than as an effect.

   To remove it: delete the .cds-stars rules here and the one div in
   components.masthead. Nothing else depends on it.  */
.cds-stars{position:absolute;inset:0;overflow:hidden;border-radius:inherit;
  pointer-events:none;}
.cds-stars span{position:absolute;inset:-40% -10%;display:block;
  background-repeat:repeat;}
/* near layer: fewer, slightly brighter, faster */
.cds-stars span:nth-child(1){
  background-image:
    radial-gradient(1.7px 1.7px at 12% 24%,rgba(196,248,238,.55),transparent),
    radial-gradient(1.4px 1.4px at 47% 12%,rgba(196,248,238,.42),transparent),
    radial-gradient(1.8px 1.8px at 73% 38%,rgba(196,248,238,.5),transparent),
    radial-gradient(1.4px 1.4px at 29% 62%,rgba(196,248,238,.38),transparent),
    radial-gradient(1.6px 1.6px at 88% 71%,rgba(196,248,238,.46),transparent),
    radial-gradient(1.3px 1.3px at 60% 88%,rgba(196,248,238,.36),transparent);
  background-size:460px 300px;
  animation:cds-drift-a 62s linear infinite;}
/* mid layer */
.cds-stars span:nth-child(2){
  background-image:
    radial-gradient(1.2px 1.2px at 8% 55%,rgba(170,228,222,.34),transparent),
    radial-gradient(1.2px 1.2px at 34% 31%,rgba(170,228,222,.3),transparent),
    radial-gradient(1.3px 1.3px at 61% 78%,rgba(170,228,222,.32),transparent),
    radial-gradient(1.2px 1.2px at 82% 18%,rgba(170,228,222,.28),transparent),
    radial-gradient(1.2px 1.2px at 95% 49%,rgba(170,228,222,.3),transparent),
    radial-gradient(1.1px 1.1px at 18% 86%,rgba(170,228,222,.26),transparent);
  background-size:340px 240px;
  animation:cds-drift-b 98s linear infinite;}
/* far layer: dust */
.cds-stars span:nth-child(3){
  background-image:
    radial-gradient(1px 1px at 20% 15%,rgba(150,210,208,.22),transparent),
    radial-gradient(1px 1px at 55% 47%,rgba(150,210,208,.2),transparent),
    radial-gradient(1px 1px at 77% 84%,rgba(150,210,208,.2),transparent),
    radial-gradient(1px 1px at 41% 91%,rgba(150,210,208,.18),transparent),
    radial-gradient(1px 1px at 90% 33%,rgba(150,210,208,.18),transparent);
  background-size:270px 190px;
  animation:cds-drift-c 150s linear infinite;}
@keyframes cds-drift-a{to{transform:translate3d(-520px,-160px,0);}}
@keyframes cds-drift-b{to{transform:translate3d(380px,-130px,0);}}
@keyframes cds-drift-c{to{transform:translate3d(-300px,100px,0);}}
/* The copy and the figure sit above the field, always. */
.cds-band-in{position:relative;z-index:1;}

/* ---------- the evidence trace, in the hero ----------
   A 7-second loop, sized to be read rather than noticed: the figure holds half
   the band and the whole cycle completes inside the time it takes to look at
   the page once. Built with stroke-dashoffset rather than a particle system -
   a short dash sliding along a path is the same effect at a thousandth of the
   cost, needs no script, and cannot desynchronise from itself the way
   independently animated dots do. */
.cds-band-in{display:flex;align-items:center;gap:2rem;position:relative;}
.cds-band-copy{flex:1 1 320px;min-width:0;}
.cds-tracefig{flex:0 1 520px;width:100%;max-width:52%;height:auto;
  pointer-events:none;overflow:visible;}

/* the resting network: drawn once on load, then held */
.cds-tf-lines path{fill:none;stroke:rgba(79,227,200,.26);stroke-width:1.2;
  stroke-dasharray:400;stroke-dashoffset:400;
  animation:cds-tf-draw 1.5s cubic-bezier(.2,.7,.3,1) forwards;}
.cds-tf-lines path:nth-child(2){animation-delay:.35s;}
.cds-tf-lines path:nth-child(3){animation-delay:.45s;}
.cds-tf-lines path:nth-child(4){animation-delay:.55s;}
@keyframes cds-tf-draw{to{stroke-dashoffset:0;}}
.cds-tf-void{fill:none;stroke:rgba(79,227,200,.2);stroke-width:1.2;
  stroke-dasharray:3 5;opacity:0;animation:cds-tf-fadein 1.2s .8s forwards;}
@keyframes cds-tf-fadein{to{opacity:1;}}

/* the pulse: a bright dash running the length of each path */
/* The dash is long and the travel is slow on purpose. A 40-unit streak
   crossing in a second and a half reads as a signal moving; the 26-unit one
   crossing in half that read as a flicker, which is how motion ends up being
   described as "there is no animation". */
.cds-tf-flow path{fill:none;stroke:var(--cds-mint);stroke-width:2.6;
  stroke-linecap:round;stroke-dasharray:44 240;stroke-dashoffset:44;
  filter:drop-shadow(0 0 8px rgba(79,227,200,.8));
  animation:cds-tf-run 6.5s cubic-bezier(.45,.05,.55,.95) 1.2s infinite;}
/* The offset range has to match the path, not exceed it. At -520 against a
   150-unit spine the streak left the line a fifth of the way into its own
   travel window and the rest of the window animated nothing - which is exactly
   what "I cannot see the animation" looks like. -200 keeps it on the path for
   the whole crossing. */
@keyframes cds-tf-run{
  0%{stroke-dashoffset:44;opacity:0;}
  4%{opacity:1;}
  26%{stroke-dashoffset:-200;opacity:1;}
  30%,100%{stroke-dashoffset:-200;opacity:0;}}

/* the branch that goes nowhere: its pulse enters and dies a third of the way */
.cds-tf-lost{fill:none;stroke:var(--cds-mint);stroke-width:2;stroke-linecap:round;
  stroke-dasharray:22 500;stroke-dashoffset:22;
  animation:cds-tf-die 6.5s ease-out 2.3s infinite;}
@keyframes cds-tf-die{
  0%{stroke-dashoffset:22;opacity:0;}
  5%{opacity:.9;}
  22%{stroke-dashoffset:-150;opacity:0;}
  23%,100%{opacity:0;}}

/* query node, and the ring it throws when it fires */
.cds-tf-q{fill:var(--cds-mint);filter:drop-shadow(0 0 8px rgba(79,227,200,.6));}
.cds-tf-ping{fill:none;stroke:var(--cds-mint);stroke-width:1.5;r:5;opacity:0;
  animation:cds-tf-ping 6.5s ease-out 1.2s infinite;}
@keyframes cds-tf-ping{0%{r:5;opacity:.9;}22%{r:26;opacity:0;}100%{opacity:0;}}
.cds-tf-hub{fill:var(--cds-void);stroke:var(--cds-mint);stroke-width:1.6;}
.cds-tf-hubring{fill:none;stroke:var(--cds-mint);stroke-width:1.4;r:4;opacity:0;
  animation:cds-tf-ping 6.5s ease-out 2.05s infinite;}

.cds-tf-label text{font-family:var(--cds-mono);font-size:10px;letter-spacing:.14em;
  text-transform:uppercase;fill:rgba(255,255,255,.34);}

/* page markers: dim until the pulse arrives, then lit */
.cds-tf-page g{animation:cds-tf-land 6.5s ease-out 1.2s infinite;}
@keyframes cds-tf-land{0%,14%{opacity:.3;}22%{opacity:1;}64%,100%{opacity:.3;}}
.cds-tf-page rect{fill:rgba(79,227,200,.06);stroke:rgba(79,227,200,.5);stroke-width:1.2;}
.cds-tf-page text{font-family:var(--cds-mono);font-size:12px;letter-spacing:.05em;
  fill:rgba(255,255,255,.62);}
.cds-tf-land{fill:none;stroke:var(--cds-mint);stroke-width:1.4;r:12;opacity:0;
  animation:cds-tf-hit 6.5s ease-out 1.2s infinite;animation-delay:inherit;}
@keyframes cds-tf-hit{0%,14%{r:12;opacity:0;}18%{opacity:.8;}30%{r:26;opacity:0;}
  100%{opacity:0;}}

/* Below this the figure would sit under the type instead of beside it. */
@media (max-width:1100px){.cds-tracefig{display:none;}}

/* ---------- statistics, overlapping the band ---------- */
.cds-ribbon{display:flex;flex-wrap:wrap;gap:.7rem;margin:0 0 1.1rem 0;
  padding:0;position:relative;z-index:2;}
.cds-stat{flex:1 1 170px;padding:.85rem .95rem;border-radius:var(--cds-r-in);
  background:var(--cds-card);box-shadow:var(--cds-lift);
  animation:cds-rise .5s cubic-bezier(.2,.7,.3,1) both;}
.cds-stat:nth-child(2){animation-delay:.07s;}
.cds-stat:nth-child(3){animation-delay:.14s;}
.cds-stat:nth-child(4){animation-delay:.21s;}
@keyframes cds-rise{from{opacity:0;transform:translateY(9px);}to{opacity:1;transform:none;}}
.cds-stat-v{font-family:var(--cds-display)!important;font-variation-settings:'wdth' 112;
  font-size:1.85rem;line-height:1;color:var(--cds-pine-deep);font-weight:700;
  letter-spacing:-.02em;}
.cds-stat-k{font-family:var(--cds-mono);font-size:.61rem;letter-spacing:.12em;
  text-transform:uppercase;color:var(--cds-pine);margin-top:.42rem;font-weight:500;}
.cds-stat-n{font-size:.74rem;color:var(--cds-ink-soft);margin-top:.2rem;line-height:1.35;}

/* ---------- corpus line: the documentation register ---------- */
.cds-corpus{font-family:var(--cds-mono);font-size:.67rem;color:var(--cds-ink-faint);
  padding:0 .9rem 1.15rem;display:flex;flex-wrap:wrap;gap:.55rem;align-items:center;}
.cds-corpus b{color:var(--cds-ink-soft);font-weight:500;}
.cds-corpus i{color:var(--cds-rule);font-style:normal;}

/* ---------- query chips ---------- */
.cds-group{font-family:var(--cds-mono);font-size:.64rem;letter-spacing:.13em;
  text-transform:uppercase;color:var(--cds-ink-faint);margin:1.5rem 0 .55rem 0;
  display:flex;align-items:center;gap:.6rem;}
.cds-group::after{content:"";flex:1;height:1px;background:var(--cds-rule);}
.cds-group b{color:var(--cds-pine);font-weight:600;}
.cds-group.refuse b{color:var(--cds-clay);}
div[data-testid='stHorizontalBlock'] .stButton>button{width:100%;text-align:left;
  background:var(--cds-card);color:var(--cds-ink);border:none;box-shadow:var(--cds-lift);
  border-radius:var(--cds-r-in);font-weight:400;font-size:.87rem;line-height:1.45;
  padding:.78rem .9rem;min-height:72px;white-space:normal;
  transition:box-shadow .16s,transform .16s,color .16s;}
div[data-testid='stHorizontalBlock'] .stButton>button:hover{box-shadow:var(--cds-lift-hi);
  transform:translateY(-2px);color:var(--cds-pine-deep);}

/* ---------- stage strip ---------- */
.cds-strip{display:flex;flex-wrap:wrap;gap:.5rem;margin:.2rem 0 1.2rem 0;}
.cds-stage{flex:1 1 0;min-width:120px;padding:.62rem .8rem;border-radius:var(--cds-r-in);
  background:var(--cds-card);box-shadow:var(--cds-lift);
  animation:cds-rise .34s cubic-bezier(.2,.7,.3,1) both;}
.cds-stage:nth-child(2){animation-delay:.05s;}
.cds-stage:nth-child(3){animation-delay:.10s;}
.cds-stage:nth-child(4){animation-delay:.15s;}
.cds-stage:nth-child(5){animation-delay:.20s;}
.cds-stage-name{font-family:var(--cds-mono);font-size:.63rem;letter-spacing:.11em;
  text-transform:uppercase;color:var(--cds-ink-faint);font-weight:500;}
.cds-stage-note{font-size:.79rem;margin-top:.22rem;color:var(--cds-ink-soft);line-height:1.35;}
.cds-stage.done{background:var(--cds-pine);box-shadow:none;}
.cds-stage.done .cds-stage-name{color:rgba(255,255,255,.72);}
.cds-stage.done .cds-stage-note{color:#FFFFFF;font-weight:500;}
.cds-stage.stopped{background:var(--cds-clay);box-shadow:none;}
.cds-stage.stopped .cds-stage-name{color:rgba(255,255,255,.75);}
.cds-stage.stopped .cds-stage-note{color:#FFFFFF;font-weight:500;}
.cds-stage.skipped{background:transparent;box-shadow:none;border:1px dashed var(--cds-rule);}
.cds-stage.skipped .cds-stage-note{color:var(--cds-ink-faint);}
/* The stage that is running right now, while the model is being called. */
.cds-stage.waiting{border:1px solid var(--cds-pine-soft);
  animation:cds-rise .34s cubic-bezier(.2,.7,.3,1) both,
            cds-breathe 1.5s ease-in-out .4s infinite;}
@keyframes cds-breathe{0%,100%{box-shadow:var(--cds-lift);}
  50%{box-shadow:0 0 0 4px var(--cds-pine-soft);}}


/* ---------- stage rail ----------
   One path, five nodes. The connector is drawn on the node's ::before so a
   stopped node can kill the segment after it: the rail visibly ends where the
   refusal happened rather than fading out politely. */
.cds-rail{display:flex;flex-wrap:wrap;gap:0;margin:.4rem 0 1.4rem 0;
  background:var(--cds-card);border-radius:var(--cds-r);box-shadow:var(--cds-lift);
  padding:1.05rem .6rem .9rem;}
.cds-node{position:relative;flex:1 1 0;min-width:132px;text-align:center;
  padding:0 .5rem;animation:cds-rise .36s cubic-bezier(.2,.7,.3,1) both;}
.cds-node:nth-child(2){animation-delay:.06s;}
.cds-node:nth-child(3){animation-delay:.12s;}
.cds-node:nth-child(4){animation-delay:.18s;}
.cds-node:nth-child(5){animation-delay:.24s;}
/* the segment entering this node */
.cds-node::before{content:"";position:absolute;left:-50%;right:50%;top:9px;height:2px;
  background:var(--cds-rule);}
.cds-node:first-child::before{display:none;}
.cds-node.done::before{background:var(--cds-pine);}
.cds-node.stopped::before{background:var(--cds-clay);}
.cds-node-dot{position:relative;z-index:1;width:20px;height:20px;border-radius:50%;
  margin:0 auto .5rem;background:var(--cds-card);border:2px solid var(--cds-rule);}
.cds-node.done .cds-node-dot{background:var(--cds-pine);border-color:var(--cds-pine);}
.cds-node.stopped .cds-node-dot{background:var(--cds-clay);border-color:var(--cds-clay);}
.cds-node.skipped .cds-node-dot{border-style:dashed;}
.cds-node.waiting .cds-node-dot{border-color:var(--cds-pine);
  animation:cds-pulse 1.4s ease-out infinite;}
@keyframes cds-pulse{0%{box-shadow:0 0 0 0 var(--cds-pine-soft);}
  70%{box-shadow:0 0 0 9px rgba(11,107,96,0);}100%{box-shadow:0 0 0 0 rgba(11,107,96,0);}}
.cds-node-name{font-family:var(--cds-mono);font-size:.63rem;letter-spacing:.12em;
  text-transform:uppercase;color:var(--cds-ink-faint);font-weight:500;}
.cds-node.done .cds-node-name{color:var(--cds-pine);}
.cds-node.stopped .cds-node-name{color:var(--cds-clay);}
.cds-node-note{font-size:.76rem;margin-top:.22rem;color:var(--cds-ink-soft);
  line-height:1.35;}
.cds-node.skipped .cds-node-note{color:var(--cds-ink-faint);}

/* ---------- safety guard ---------- */
.cds-guard{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:.6rem;
  margin-bottom:.85rem;}
.cds-gate{background:var(--cds-card);border-radius:var(--cds-r-in);box-shadow:var(--cds-lift);
  padding:.72rem .85rem;animation:cds-rise .4s cubic-bezier(.2,.7,.3,1) both;}
.cds-gate-k{font-family:var(--cds-mono);font-size:.6rem;letter-spacing:.12em;
  text-transform:uppercase;color:var(--cds-ink-faint);}
.cds-gate-v{font-family:var(--cds-display);font-variation-settings:'wdth' 112;
  font-weight:700;font-size:1.05rem;letter-spacing:.02em;margin-top:.24rem;
  color:var(--cds-ink-faint);}
.cds-gate-v.pine{color:var(--cds-pine);}
.cds-gate-v.amber{color:var(--cds-amber);}
.cds-gate-v.clay{color:var(--cds-clay);}
.cds-gate-n{font-size:.73rem;color:var(--cds-ink-soft);margin-top:.18rem;line-height:1.4;}

/* ---------- column headers ---------- */
.cds-colhead{display:flex;align-items:baseline;justify-content:space-between;gap:1rem;
  margin:0 .2rem .8rem;padding-bottom:.5rem;border-bottom:1px solid var(--cds-rule);}
.cds-colhead h2{font-family:var(--cds-display)!important;font-variation-settings:'wdth' 112;
  font-weight:700;font-size:1.15rem;margin:0;letter-spacing:-.015em;
  color:var(--cds-ink)!important;}
.cds-colhead span{font-family:var(--cds-mono);font-size:.67rem;color:var(--cds-ink-faint);
  text-align:right;}

/* ---------- evidence card ---------- */
.cds-ev{background:var(--cds-card);border-radius:var(--cds-r);box-shadow:var(--cds-lift);
  padding:.95rem 1.05rem;margin-bottom:.75rem;
  animation:cds-rise .4s cubic-bezier(.2,.7,.3,1) both;}
.cds-ev-top{display:flex;align-items:center;gap:.55rem;flex-wrap:wrap;margin-bottom:.55rem;}
.cds-rank{font-family:var(--cds-mono);font-size:.7rem;font-weight:600;color:#FFFFFF;
  background:var(--cds-void);border-radius:6px;padding:.16rem .42rem;}
.cds-cid{font-family:var(--cds-mono);font-size:.8rem;font-weight:500;color:var(--cds-ink);}
.cds-where{font-size:.82rem;color:var(--cds-ink-soft);}
.cds-scores{margin:.5rem 0 .6rem 0;}
.cds-bar{position:relative;height:7px;border-radius:4px;background:var(--cds-page);
  overflow:visible;}
.cds-bar-fill{position:absolute;left:0;top:0;bottom:0;border-radius:4px;
  background:var(--cds-pine);transform-origin:left center;
  animation:cds-grow .62s cubic-bezier(.2,.75,.25,1) both;}
.cds-bar-fill.under{background:var(--cds-clay);}
@keyframes cds-grow{from{transform:scaleX(0);}to{transform:scaleX(1);}}
/* The floor is drawn through the bar, so clearing it is something you watch. */
.cds-bar-floor{position:absolute;top:-5px;bottom:-5px;width:2px;background:var(--cds-ink);
  border-radius:1px;}
.cds-scoreline{display:flex;justify-content:space-between;margin-top:.38rem;
  font-family:var(--cds-mono);font-size:.7rem;color:var(--cds-ink-soft);}
.cds-passage{font-size:.88rem;line-height:1.62;color:var(--cds-ink);max-height:220px;
  overflow-y:auto;padding:.72rem .82rem;background:var(--cds-page);
  border-radius:var(--cds-r-in);}
.cds-chips{display:flex;flex-wrap:wrap;gap:.35rem;margin-top:.6rem;}

/* ---------- chips ---------- */
.cds-chip{font-family:var(--cds-mono);font-size:.68rem;padding:.2rem .5rem;border-radius:6px;
  background:var(--cds-page);color:var(--cds-ink-soft);}
.cds-chip.pine{background:var(--cds-pine-soft);color:var(--cds-pine-deep);font-weight:500;}
.cds-chip.amber{background:var(--cds-amber-soft);color:var(--cds-amber);font-weight:500;}
.cds-chip.clay{background:var(--cds-clay-soft);color:var(--cds-clay);font-weight:500;}

/* ---------- verdict ---------- */
.cds-verdict{display:flex;flex-wrap:wrap;gap:1.3rem;padding:.9rem 1.05rem;margin-bottom:.85rem;
  border-radius:var(--cds-r);background:var(--cds-card);box-shadow:var(--cds-lift);}
.cds-metric{min-width:84px;}
.cds-metric.wide{min-width:150px;flex:1 1 150px;}
.cds-metric-k{font-family:var(--cds-mono);font-size:.61rem;letter-spacing:.12em;
  text-transform:uppercase;color:var(--cds-ink-faint);}
.cds-metric-v{font-family:var(--cds-display)!important;font-variation-settings:'wdth' 110;
  font-size:1.15rem;font-weight:700;margin-top:.22rem;letter-spacing:-.012em;}
.cds-metric.wide .cds-metric-v{font-size:.86rem;font-weight:500;line-height:1.4;
  font-family:var(--cds-body)!important;}
.cds-metric-v.pine{color:var(--cds-pine);}
.cds-metric-v.amber{color:var(--cds-amber);}
.cds-metric-v.clay{color:var(--cds-clay);}

/* ---------- claims ---------- */
.cds-summary{font-size:.95rem;line-height:1.6;color:var(--cds-ink-soft);
  margin:0 0 1rem .2rem;font-weight:400;max-width:62ch;}
.cds-claim{background:var(--cds-card);border-radius:var(--cds-r);box-shadow:var(--cds-lift);
  padding:.9rem 1.05rem;margin-bottom:.75rem;
  animation:cds-rise .4s cubic-bezier(.2,.7,.3,1) both;}
.cds-claim-head{display:flex;gap:.55rem;align-items:baseline;margin-bottom:.45rem;}
.cds-claim-n{font-family:var(--cds-mono);font-size:.68rem;font-weight:500;
  color:var(--cds-ink-faint);background:none;padding:0;}
.cds-claim-t{font-weight:400;font-size:.82rem;line-height:1.5;
  color:var(--cds-ink-soft);}
/* The quote carries a rule down its left edge: it is the part that is not ours. */
.cds-excerpt{font-size:.9rem;line-height:1.62;color:var(--cds-ink);
  background:var(--cds-pine-soft);border-left:3px solid var(--cds-pine);
  border-radius:0 var(--cds-r-in) var(--cds-r-in) 0;padding:.6rem .8rem;margin:.55rem 0;}
.cds-cite{font-family:var(--cds-mono);font-size:.72rem;color:var(--cds-ink-soft);}
.cds-dropped{background:var(--cds-clay-soft);border-radius:var(--cds-r);
  padding:.8rem 1.05rem;margin-bottom:.65rem;}
.cds-dropped .cds-claim-t{text-decoration:line-through;color:var(--cds-clay);font-weight:500;}
.cds-why{font-family:var(--cds-mono);font-size:.71rem;color:var(--cds-clay);margin-top:.35rem;}


/* ---------- the quote ----------
   The one thing on the page allowed to be big. Everything else was reduced to
   make room for it: this is guideline text, verbatim, checked against the chunk
   it came from, and it is the only text here that is not ours. */
.cds-quote{font-family:var(--cds-display)!important;font-variation-settings:'wdth' 104;
  font-size:1.2rem!important;line-height:1.45;font-weight:500;letter-spacing:-.011em;
  color:var(--cds-ink);margin:.5rem 0 .7rem;padding:0 0 0 1rem;
  border-left:3px solid var(--cds-pine);background:none;}
.cds-notice{font-family:var(--cds-mono);font-size:.68rem;color:var(--cds-ink-faint);
  margin-top:.45rem;line-height:1.5;}

/* ---------- refusal: the void, made literal ---------- */
.cds-refusal{position:relative;overflow:hidden;border-radius:var(--cds-r);
  background:linear-gradient(158deg,#071019 0%,#0D1D2A 100%);
  padding:1.35rem 1.4rem;animation:cds-rise .42s cubic-bezier(.2,.7,.3,1) both;}
.cds-refusal::after{content:"";position:absolute;right:-120px;bottom:-165px;width:340px;
  height:340px;border-radius:50%;border:1px solid rgba(163,44,34,.22);
  border-right-color:transparent;border-top-color:transparent;pointer-events:none;}
.cds-refusal-tier{display:inline-block;font-family:var(--cds-mono);font-size:.67rem;
  letter-spacing:.13em;text-transform:uppercase;color:#071019;background:#FFFFFF;
  font-weight:600;border-radius:6px;padding:.16rem .5rem;}
.cds-refusal h3{font-family:var(--cds-display)!important;font-variation-settings:'wdth' 112;
  font-weight:700;font-size:1.3rem;margin:.65rem 0 .7rem 0;color:#FFFFFF!important;
  letter-spacing:-.018em;}
.cds-refusal p{font-size:.93rem;line-height:1.68;color:rgba(255,255,255,.74);
  margin:0 0 .6rem 0;position:relative;}
.cds-refusal .cds-why{color:#4FE3C8;opacity:.85;position:relative;}

/* ---------- notes, empty, footer ---------- */
.cds-note{background:var(--cds-amber-soft);padding:.8rem 1rem;border-radius:var(--cds-r-in);
  font-size:.87rem;line-height:1.58;color:var(--cds-ink);margin-bottom:.9rem;}
.cds-note b{color:var(--cds-amber);}
.cds-empty{background:transparent;border:1px dashed var(--cds-rule);border-radius:var(--cds-r);
  padding:2.2rem 1.2rem;text-align:center;color:var(--cds-ink-faint);font-size:.88rem;
  line-height:1.62;}
.cds-foot{margin-top:2.4rem;padding:1.1rem 1.2rem;background:var(--cds-card);
  border-radius:var(--cds-r);font-size:.76rem;line-height:1.72;color:var(--cds-ink-faint);}
.cds-foot b{color:var(--cds-ink-soft);font-weight:600;}
.cds-foot .sign{font-family:var(--cds-display);font-variation-settings:'wdth' 118;
  font-weight:700;color:var(--cds-ink);letter-spacing:.02em;}

/* ---------- sidebar, set as a documentation rail ---------- */
section[data-testid='stSidebar']{background:var(--cds-card);
  border-right:1px solid var(--cds-rule);}
section[data-testid='stSidebar'] .cds-sb-h{font-family:var(--cds-mono);font-size:.62rem;
  letter-spacing:.14em;text-transform:uppercase;color:var(--cds-pine);
  margin:1.3rem 0 .4rem 0;font-weight:500;padding-bottom:.3rem;
  border-bottom:1px solid var(--cds-rule);}
section[data-testid='stSidebar'] .cds-sb-t{font-size:.82rem;line-height:1.58;
  color:var(--cds-ink-soft);}
section[data-testid='stSidebar'] .cds-sb-t b{color:var(--cds-ink);}


/* ---------- nav rail ----------
   The active page is marked by a bar that grows in beside it, not by a filled
   background. A filled row is the same weight as a button and reads as
   something you are about to press; a bar in the margin reads as where you
   are. The inactive rows carry a dim rule in the same column, so the mark
   lands on a track that was already there instead of appearing from nowhere. */
section[data-testid='stSidebar'] div[role='radiogroup']{gap:0;}
section[data-testid='stSidebar'] div[role='radiogroup'] label{
  position:relative;padding:.46rem .6rem .46rem .95rem;border-radius:0;
  transition:color .16s,padding .16s;}
section[data-testid='stSidebar'] div[role='radiogroup'] label::before{
  content:"";position:absolute;left:0;top:18%;bottom:18%;width:2px;
  background:var(--cds-rule);transition:background .18s;}
section[data-testid='stSidebar'] div[role='radiogroup'] label:hover{
  padding-left:1.1rem;}
section[data-testid='stSidebar'] div[role='radiogroup'] label:hover p{
  color:var(--cds-pine);}
section[data-testid='stSidebar'] div[role='radiogroup'] label p{font-size:.88rem;
  font-weight:400;color:var(--cds-ink-soft);transition:color .16s;}
section[data-testid='stSidebar'] div[role='radiogroup'] label:has(input:checked)::before{
  background:var(--cds-pine);animation:cds-mark .32s cubic-bezier(.2,.7,.3,1) both;}
section[data-testid='stSidebar'] div[role='radiogroup'] label:has(input:checked) p{
  color:var(--cds-ink);font-weight:600;}
@keyframes cds-mark{from{transform:scaleY(0);}to{transform:scaleY(1);}}
/* The radio dot stays. The SPAN a first guess reaches for here is not the
   glyph - it is the visually-hidden wrapper holding the real input element,
   and display:none on it takes the row out of the keyboard order and off the
   accessibility tree to remove a circle.

   Note for anyone editing these comments: never write a tag name in angle
   brackets in here. Streamlit only injects an html block into the page when it
   reads as style-only, and one tag-shaped string inside a CSS comment is
   enough to fail that test. The whole stylesheet is then dropped in silence -
   no error, no styles, and an unconstrained SVG filling the viewport. The bar in the margin says where you
   are; the dot says what is selected and what has focus. Two marks is a small
   cost, and the alternative was a nav a keyboard could not reach. */

/* ---------- sidebar status ---------- */
.cds-statuses{margin-top:.2rem;}
.cds-status{display:flex;justify-content:space-between;gap:.6rem;align-items:center;
  padding:.36rem 0;border-bottom:1px solid var(--cds-rule);font-size:.76rem;
  color:var(--cds-ink-faint);position:relative;padding-left:.85rem;}
/* the same dot language as the verification column, so the panel reads as an
   instrument rather than as a list of settings */
.cds-status::before{content:"";position:absolute;left:0;top:50%;margin-top:-3px;
  width:6px;height:6px;border-radius:50%;background:var(--cds-rule);}
.cds-status.live::before{background:var(--cds-pine);
  animation:cds-live 2.4s ease-in-out infinite;}
.cds-status:last-child{border-bottom:none;}
.cds-status b{font-family:var(--cds-mono);font-size:.73rem;font-weight:500;
  color:var(--cds-ink);text-align:right;}
.cds-status b.pine{color:var(--cds-pine);}
.cds-status b.amber{color:var(--cds-amber);}
.cds-status b.clay{color:var(--cds-clay);}
.cds-live{display:inline-block;width:7px;height:7px;border-radius:50%;
  background:var(--cds-pine);margin-right:.35rem;
  animation:cds-live 2.2s ease-in-out infinite;}
@keyframes cds-live{0%,100%{opacity:1;}50%{opacity:.35;}}

/* ---------- shared page furniture ---------- */
.cds-subhead{font-family:var(--cds-mono);font-size:.64rem;letter-spacing:.13em;
  text-transform:uppercase;color:var(--cds-ink-faint);margin:1.1rem 0 .5rem;}
.cds-count{font-family:var(--cds-mono);font-size:.73rem;color:var(--cds-ink-faint);
  margin:.2rem 0 .8rem;}
.cds-ribbon.flat{margin:0 0 1.2rem 0;padding:0;}
.cds-kvs{background:var(--cds-card);border-radius:var(--cds-r);box-shadow:var(--cds-lift);
  padding:.4rem 1.05rem;margin-bottom:1rem;}
.cds-kv{display:flex;justify-content:space-between;gap:1rem;padding:.52rem 0;
  border-bottom:1px solid var(--cds-rule);font-size:.85rem;color:var(--cds-ink-soft);}
.cds-kv:last-child{border-bottom:none;}
.cds-kv b{font-family:var(--cds-mono);font-size:.79rem;font-weight:500;color:var(--cds-ink);
  text-align:right;}

/* ---------- guardrail tiers ---------- */
.cds-tiers{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:.7rem;
  margin-bottom:1.1rem;}
.cds-tier{display:flex;gap:.65rem;align-items:flex-start;background:var(--cds-card);
  border-radius:var(--cds-r);box-shadow:var(--cds-lift);padding:.85rem .95rem;
  animation:cds-rise .4s cubic-bezier(.2,.7,.3,1) both;}
.cds-tier-t{font-weight:600;font-size:.9rem;line-height:1.35;}
.cds-tier-n{font-size:.79rem;color:var(--cds-ink-soft);line-height:1.5;margin-top:.2rem;}
.cds-cleared{background:var(--cds-pine-soft);color:var(--cds-pine-deep);
  border-radius:var(--cds-r);padding:1rem 1.15rem;font-size:.92rem;line-height:1.55;}

/* ---------- units ---------- */
.cds-conv{background:var(--cds-card);border-radius:var(--cds-r);box-shadow:var(--cds-lift);
  padding:.9rem 1.05rem;margin-bottom:.8rem;}
.cds-conv-line{font-family:var(--cds-display);font-variation-settings:'wdth' 110;
  font-size:1.28rem;font-weight:700;letter-spacing:-.015em;display:flex;
  align-items:center;gap:.6rem;flex-wrap:wrap;color:var(--cds-ink);}
.cds-conv-arrow{color:var(--cds-pine);}
.cds-conv-note{font-size:.79rem;color:var(--cds-ink-soft);line-height:1.5;margin-top:.45rem;}
.cds-conv-k{font-family:var(--cds-mono);font-size:.62rem;letter-spacing:.13em;
  text-transform:uppercase;color:var(--cds-ink-faint);margin-top:.55rem;}
.cds-conv-k:first-child{margin-top:0;}
.cds-conv-q{font-family:var(--cds-mono);font-size:.8rem;line-height:1.55;
  color:var(--cds-ink);margin-top:.2rem;word-break:break-word;}

/* ---------- pipeline ---------- */
.cds-pipeline{margin-bottom:1.2rem;}
.cds-layer{background:var(--cds-card);border-radius:var(--cds-r);box-shadow:var(--cds-lift);
  padding:.85rem 1.05rem;animation:cds-rise .4s cubic-bezier(.2,.7,.3,1) both;}
.cds-layer.end{background:var(--cds-pine-soft);box-shadow:none;}
.cds-layer-h{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap;margin-bottom:.35rem;}
.cds-layer-m{font-family:var(--cds-mono);font-size:.74rem;color:var(--cds-ink-faint);}
.cds-layer-n{font-size:.85rem;line-height:1.55;color:var(--cds-ink-soft);}
.cds-layer-arrow{text-align:center;color:var(--cds-ink-faint);font-size:1rem;
  line-height:1;margin:.3rem 0;}

/* ---------- decisions ---------- */
.cds-decision{background:var(--cds-card);border-radius:var(--cds-r);box-shadow:var(--cds-lift);
  padding:.9rem 1.05rem;margin-bottom:.7rem;border-left:3px solid var(--cds-pine);}
.cds-decision-t{font-family:var(--cds-display);font-variation-settings:'wdth' 110;
  font-weight:700;font-size:1rem;letter-spacing:-.012em;color:var(--cds-ink);}
.cds-decision-n{font-size:.85rem;line-height:1.6;color:var(--cds-ink-soft);margin-top:.3rem;}

/* ---------- history ---------- */
.cds-hist{background:var(--cds-card);border-radius:var(--cds-r);box-shadow:var(--cds-lift);
  padding:.85rem 1.05rem;margin-bottom:.65rem;display:flex;gap:.8rem;align-items:flex-start;}
.cds-hist-q{font-weight:500;font-size:.92rem;line-height:1.45;color:var(--cds-ink);}
.cds-hist-m{font-family:var(--cds-mono);font-size:.72rem;color:var(--cds-ink-faint);
  margin-top:.28rem;}

/* ---------- markdown inside the report page ---------- */
.stMarkdown table{border-collapse:collapse;width:100%;font-size:.82rem;}
.stMarkdown th,.stMarkdown td{border:1px solid var(--cds-rule);padding:.4rem .55rem;
  text-align:left;}
.stMarkdown th{background:var(--cds-pine-soft);color:var(--cds-pine-deep);
  font-family:var(--cds-mono);font-size:.72rem;font-weight:500;}
.stMarkdown blockquote{border-left:3px solid var(--cds-rule);padding-left:.9rem;
  color:var(--cds-ink-soft);font-size:.85rem;}


/* ---------- Streamlit's own chrome ----------
   These are the parts Streamlit paints itself. Left alone they stay light when
   the tokens go dark, which is worse than no dark theme: a white input on a
   near-black page is the only thing on screen a judge will look at. */
/* Selector names are read off the DOM, not guessed: Streamlit 1.6x labels
   these with data-testid, and the emotion class names change between builds. */
[data-testid='stHeader'],.stAppHeader{background:transparent!important;}
[data-testid='stWidgetLabel'],[data-testid='stWidgetLabel'] p,
[data-testid='stWidgetLabel'] label{color:var(--cds-ink-soft)!important;
  font-size:.82rem!important;}
[data-testid='stTextInputRootElement'],div[data-baseweb='input'],
div[data-baseweb='base-input'],[data-testid='stNumberInputContainer'],
div[data-baseweb='select']>div{background:var(--cds-card)!important;
  border-color:var(--cds-rule)!important;}
[data-testid='stTextInputRootElement'] input,
[data-testid='stNumberInputContainer'] input{background:transparent!important;}
.stTextInput input,.stNumberInput input,div[data-baseweb='select']{
  color:var(--cds-ink)!important;}
.stTextInput input::placeholder{color:var(--cds-ink-faint)!important;}
li[role='option'],div[data-baseweb='popover'] ul{background:var(--cds-card)!important;
  color:var(--cds-ink)!important;}
.stSlider [data-baseweb='slider'] div[role='slider']{border-color:var(--cds-pine)!important;}
[data-testid='stSliderTickBarMin'],[data-testid='stSliderTickBarMax'],
[data-testid='stSliderThumbValue']{color:var(--cds-ink-faint)!important;}
.stCaption,.stCaption p{color:var(--cds-ink-faint)!important;}
.stCode,pre,code{background:var(--cds-card)!important;color:var(--cds-ink)!important;}


/* ---------- surfaces: a hairline in the dark, a shadow in the light ----------
   A shadow needs something to fall on. On a near-black page it does nothing,
   and the cards float without edges, which is what makes a dark dashboard look
   soft. The border is what holds an instrument panel together, so it is drawn
   only where the shadow stops working. */
.cds-ev,.cds-claim,.cds-verdict,.cds-rail,.cds-kvs,.cds-conv,.cds-layer,
.cds-decision,.cds-tier,.cds-hist,.cds-stat,.cds-foot,.cds-log,.cds-guard{
  border:1px solid var(--cds-border);}

/* ---------- the trace ----------
   The claim number and the passage that fed it carry the same marker. It is
   the whole "this sentence came from this page" argument, and it costs one
   badge in two places rather than a graph. */
.cds-trace-n{font-family:var(--cds-mono);font-size:.66rem;font-weight:600;
  color:var(--cds-void);background:var(--cds-mint);border-radius:3px;
  padding:.06rem .3rem;margin-right:.28rem;}
.cds-trace{font-family:var(--cds-mono);font-size:.66rem;color:var(--cds-ink-faint);
  margin-top:.55rem;padding-top:.5rem;border-top:1px solid var(--cds-rule);
  display:flex;align-items:center;gap:.35rem;}
/* The passage that was actually quoted, once the answer exists. */
.cds-ev.cited{box-shadow:var(--cds-lift), inset 3px 0 0 var(--cds-mint);
  animation:cds-cite .5s cubic-bezier(.2,.7,.3,1) both;}
@keyframes cds-cite{from{opacity:.55;}to{opacity:1;}}

/* ---------- verification: a diagnostic column ---------- */
.cds-guard{background:var(--cds-card);border-radius:var(--cds-r);
  box-shadow:var(--cds-lift);padding:.5rem .95rem;margin-bottom:.85rem;
  display:block;}
.cds-gaterow{display:flex;align-items:center;gap:.7rem;padding:.5rem 0;
  border-bottom:1px solid var(--cds-rule);position:relative;
  animation:cds-rise .34s cubic-bezier(.2,.7,.3,1) both;}
.cds-gaterow:nth-child(2){animation-delay:.07s;}
.cds-gaterow:nth-child(3){animation-delay:.14s;}
.cds-gaterow:nth-child(4){animation-delay:.21s;}
.cds-gaterow:last-child{border-bottom:none;}
/* the vertical line running the column */
.cds-gaterow::before{content:"";position:absolute;left:3px;top:0;bottom:0;width:1px;
  background:var(--cds-rule);}
.cds-gaterow:first-child::before{top:50%;}
.cds-gaterow:last-child::before{bottom:50%;}
.cds-gate-dot{position:relative;z-index:1;width:7px;height:7px;border-radius:50%;
  flex:0 0 7px;background:var(--cds-rule);}
.cds-gaterow.pine .cds-gate-dot{background:var(--cds-pine);}
.cds-gaterow.amber .cds-gate-dot{background:var(--cds-amber);}
.cds-gaterow.clay .cds-gate-dot{background:var(--cds-clay);
  animation:cds-live 1.8s ease-in-out infinite;}
.cds-gate-k{font-family:var(--cds-mono);font-size:.66rem;letter-spacing:.11em;
  text-transform:uppercase;color:var(--cds-ink-soft);min-width:104px;}
.cds-gate-n{font-family:var(--cds-mono);font-size:.7rem;color:var(--cds-ink-faint);
  flex:1;}
.cds-gate-v{font-family:var(--cds-mono);font-size:.72rem;font-weight:600;
  letter-spacing:.06em;color:var(--cds-ink-faint);}
.cds-gaterow.pine .cds-gate-v{color:var(--cds-pine);}
.cds-gaterow.amber .cds-gate-v{color:var(--cds-amber);}
.cds-gaterow.clay .cds-gate-v{color:var(--cds-clay);}

/* ---------- activity log ---------- */
.cds-log{background:var(--cds-card);border-radius:var(--cds-r);box-shadow:var(--cds-lift);
  padding:.55rem .95rem;margin-bottom:.85rem;}
.cds-logrow{display:flex;gap:.75rem;align-items:baseline;padding:.28rem 0;
  font-family:var(--cds-mono);font-size:.71rem;
  animation:cds-rise .3s cubic-bezier(.2,.7,.3,1) both;}
.cds-logrow:nth-child(2){animation-delay:.05s;}
.cds-logrow:nth-child(3){animation-delay:.10s;}
.cds-logrow:nth-child(4){animation-delay:.15s;}
.cds-logrow:nth-child(5){animation-delay:.20s;}
.cds-log-t{color:var(--cds-ink-faint);}
.cds-log-ms{color:var(--cds-pine);min-width:62px;text-align:right;}
.cds-log-m{color:var(--cds-ink-soft);}


/* ---------- surface polish ----------
   Four details that are only noticed when they are missing. */

/* 1. Cards lift toward the reader on hover. 140ms, and a single pixel of
      travel: enough to answer "is this a surface", not enough to bounce. */
.cds-ev,.cds-claim,.cds-tier,.cds-decision,.cds-hist,.cds-conv{
  transition:box-shadow .16s ease,transform .16s ease;}
.cds-ev:hover,.cds-claim:hover,.cds-tier:hover,.cds-decision:hover,
.cds-hist:hover,.cds-conv:hover{box-shadow:var(--cds-lift-hi);
  transform:translateY(-1px);}

/* 2. Figures line up in columns. Every score, timing and page number in this
      interface is meant to be compared with the one above it, and proportional
      digits make that comparison a little harder for no reason. */
.cds-scoreline,.cds-log,.cds-gate-n,.cds-metric-v,.cds-stat-v,.cds-kv b,
.cds-status b,.cds-cid,.cds-cite{font-variant-numeric:tabular-nums;}

/* 3. The passage boxes scroll. A default scrollbar in the middle of a dark
      card is the loudest thing on the page. */
.cds-passage::-webkit-scrollbar{width:8px;}
.cds-passage::-webkit-scrollbar-track{background:transparent;}
.cds-passage::-webkit-scrollbar-thumb{background:var(--cds-rule);border-radius:8px;
  border:2px solid transparent;background-clip:content-box;}
.cds-passage::-webkit-scrollbar-thumb:hover{background:var(--cds-ink-faint);
  background-clip:content-box;}
.cds-passage{scrollbar-width:thin;scrollbar-color:var(--cds-rule) transparent;}

/* 4. Selecting guideline text is something a reader here actually does - to
      paste a quote into a note, or to check it against the PDF. */
::selection{background:var(--cds-pine-soft);color:var(--cds-ink);}
[data-testid='stSidebar'] ::selection{background:var(--cds-pine-soft);}

/* 5. A hairline of light along the top of the band, so it reads as a lit
      surface rather than as a hole cut in the page. */
.cds-band{box-shadow:inset 0 1px 0 rgba(255,255,255,.06),
  0 10px 30px rgba(4,10,18,.28);}

/* 6. Type rendering. Archivo at display sizes benefits from it and the body
      face stops looking heavy on the dark theme. */
html,body{-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale;}


/* ---------- the rail and the controls ----------
   The same treatment as the surfaces on the right: a lit top edge instead of a
   shadow where the ground is dark, one radius language, and a focus ring that
   is visible without being loud. These are the parts of the page a judge
   actually touches, and they were still wearing Streamlit's defaults. */

/* The sidebar is a panel, not a background: it carries its own edge rather
   than relying on a border that disappears against the page in dark. */
section[data-testid='stSidebar']{
  box-shadow:inset -1px 0 0 var(--cds-rule), 2px 0 20px rgba(4,10,18,.14);
  border-right:none;}
section[data-testid='stSidebar'] > div{padding-top:.4rem;}

/* Section headers get a mark in the margin, the same one the nav rail uses,
   so the sidebar reads as one system of labels rather than three. */
section[data-testid='stSidebar'] .cds-sb-h{position:relative;padding-left:.6rem;}
section[data-testid='stSidebar'] .cds-sb-h::before{content:"";position:absolute;
  left:0;top:.1rem;bottom:.45rem;width:2px;background:var(--cds-pine);
  opacity:.55;}

/* Inputs, selects and number fields: one surface language. */
[data-testid='stTextInputRootElement'],div[data-baseweb='input'],
div[data-baseweb='base-input'],[data-testid='stNumberInputContainer'],
div[data-baseweb='select']>div{
  border-radius:var(--cds-r-in)!important;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.03);
  transition:border-color .16s ease,box-shadow .16s ease;}
[data-testid='stTextInputRootElement']:focus-within,
[data-testid='stNumberInputContainer']:focus-within,
div[data-baseweb='select']>div:focus-within{
  border-color:var(--cds-pine)!important;
  box-shadow:0 0 0 3px var(--cds-pine-soft);}
div[data-baseweb='select']>div:hover,
[data-testid='stTextInputRootElement']:hover{border-color:var(--cds-ink-faint)!important;}

/* The dropdown menu, which Streamlit leaves on its own white surface. */
div[data-baseweb='popover'] ul{border:1px solid var(--cds-rule);
  border-radius:var(--cds-r-in);box-shadow:var(--cds-lift-hi);overflow:hidden;}
li[role='option']{font-size:.87rem;}
li[role='option']:hover{background:var(--cds-pine-soft)!important;
  color:var(--cds-pine-deep)!important;}

/* Slider: the filled part is the same teal as everything else that means
   "held", and the thumb gets the card's own elevation. */
.stSlider [data-baseweb='slider'] [role='slider']{box-shadow:var(--cds-lift-hi);}
[data-testid='stSliderThumbValue']{font-family:var(--cds-mono);font-size:.72rem;}

/* Buttons: press moves them, focus rings them. */
.stButton>button{box-shadow:var(--cds-lift);}
.stButton>button:active{transform:translateY(1px);box-shadow:var(--cds-lift);}
.stButton>button:focus-visible{outline:2px solid var(--cds-pine);outline-offset:2px;}

/* The page scrollbars, which are the last default surface on screen. */
::-webkit-scrollbar{width:11px;height:11px;}
::-webkit-scrollbar-track{background:transparent;}
::-webkit-scrollbar-thumb{background:var(--cds-rule);border-radius:8px;
  border:3px solid transparent;background-clip:content-box;}
::-webkit-scrollbar-thumb:hover{background:var(--cds-ink-faint);
  background-clip:content-box;}

/* ---------- quality floor ---------- */
:focus-visible{outline:2px solid var(--cds-pine);outline-offset:2px;}
@media (max-width:820px){
  .cds-title{font-size:1.85rem;}
  /* No overlap at this width: one card would sit on the band and the rest
     below it, which reads as a mistake rather than as a device. */
  .cds-band{padding:1.2rem 1.15rem 1.5rem;}
  .cds-band::after{display:none;}
  .cds-ribbon{margin-top:.7rem;padding:0;}
  .cds-corpus{padding:0 .2rem 1rem;}
}
@media (prefers-reduced-motion:reduce){
  *{animation:none!important;transition:none!important;}
  .cds-bar-fill{transform:scaleX(1)!important;}
}
"""


def inject(st, dark: bool = False) -> None:
    """Put the stylesheet on the page without markdown touching it.

    `dark` swaps the token block only. The band, the mark and the refusal are
    the same colour in both themes, so the identity does not move when the room
    does - which is the reason the toggle exists: a demo room is either bright
    enough that a dark page washes out, or dim enough that a light one glares,
    and that is not knowable until you are standing in it.

    `st.markdown(..., unsafe_allow_html=True)` runs the string through a
    markdown pass first, and a stylesheet is not markdown: a CSS attribute
    selector carrying its own quotes ends the tag early and the remainder of the
    file is rendered onto the page as text. `st.html` writes the block
    verbatim, so it is used wherever it exists and markdown is only the
    fallback for older Streamlit.
    """
    # Style tags and nothing else, on purpose. `st.html` checks whether the
    # content is style-only, and injects it into the page when it is; anything
    # else - including the two <link rel="stylesheet"> tags that used to sit in
    # front of this - makes it a component, which renders in its own frame where
    # a stylesheet reaches nothing. The failure is total and silent: no error,
    # no styles, and an unconstrained SVG filling the screen.
    #
    # The fonts come in through the @import instead, which is inside the style
    # tag and so survives the check.
    block = f'<style>@import url("{FONTS}");{tokens(dark)}{CSS}</style>'
    if hasattr(st, "html"):
        st.html(block)
    else:
        st.markdown(block, unsafe_allow_html=True)
