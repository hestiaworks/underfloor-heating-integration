/**
 * Underfloor heating — the page.
 *
 * One file, one shadow root, no build step, ported from the canvas designs
 * "UFH Module" and "UFH Setup" (the source of truth for layout and wording),
 * sharing its look and its pieces (period picker, chart gestures, patching)
 * with the boiler page. It reads everything over underfloor_heating/*.
 *
 * Two rules of the stylesheet, kept from room_thermostat:
 *   1. A border is ALWAYS var(--line), never var(--accent).
 *   2. Accent as text is var(--accent-ink), never var(--accent).
 * Open water is blue (var(--c-return)), as on the canvas.
 */

const FONT_FACES = `
@font-face { font-family:Barlow; font-style:normal; font-weight:400; font-display:swap;
  src:url('/underfloor_heating/frontend/fonts/barlow-400.woff2') format('woff2'); }
@font-face { font-family:Barlow; font-style:normal; font-weight:500; font-display:swap;
  src:url('/underfloor_heating/frontend/fonts/barlow-500.woff2') format('woff2'); }
@font-face { font-family:Barlow; font-style:normal; font-weight:600; font-display:swap;
  src:url('/underfloor_heating/frontend/fonts/barlow-600.woff2') format('woff2'); }
@font-face { font-family:Barlow; font-style:normal; font-weight:700; font-display:swap;
  src:url('/underfloor_heating/frontend/fonts/barlow-700.woff2') format('woff2'); }
@font-face { font-family:'Roboto Mono'; font-style:normal; font-weight:400 500; font-display:swap;
  src:url('/underfloor_heating/frontend/fonts/roboto-mono-latin.woff2') format('woff2'); }`;

// @font-face inside a shadow root is ignored by Chromium, so the faces go in the document.
const installFonts = () => {
  const id = "underfloor-heating-fonts";
  if (document.getElementById(id)) return;
  const style = document.createElement("style");
  style.id = id;
  style.textContent = FONT_FACES;
  document.head.appendChild(style);
};


const STYLES = `
.save-state{font:400 13px/1.2 Barlow,sans-serif;color:var(--muted);white-space:nowrap}
.save-state.dirty{color:var(--accent-ink)}
.save-state.ok{color:var(--ok)}
button.save-state.bad{border:0;background:none;padding:0;color:var(--danger);text-decoration:underline;cursor:pointer;white-space:normal;text-align:right;max-width:280px}
.btn:disabled{opacity:.45;cursor:default}
.stp{display:inline-flex;align-items:stretch;flex:none;border:1px solid var(--line);border-radius:2px;background:var(--canvas)}
.stp input.inp{border:0;border-radius:0;width:68px;min-width:0;text-align:center;padding:0 4px;-moz-appearance:textfield;appearance:textfield}
.stp .inp::-webkit-outer-spin-button,.stp .inp::-webkit-inner-spin-button{-webkit-appearance:none;margin:0}
.stp .sb{width:36px;min-height:36px;border:0;background:var(--raised);color:var(--ink);font:500 18px/1 Barlow,sans-serif;cursor:pointer;touch-action:manipulation;-webkit-user-select:none;user-select:none;padding:0}
.stp .sb:first-child{border-right:1px solid var(--line)}
.stp .sb:last-child{border-left:1px solid var(--line)}
.stp .sb:disabled{color:var(--disabled);cursor:default}
.stp .sb:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
.stp.err{border-color:var(--danger)}
.inpu{flex-wrap:wrap}
.ferr{flex-basis:100%;font:400 13px/1.4 Barlow,sans-serif;color:var(--danger)}
@container page (max-width:760px){.save-state{display:none}.save-state.ok,button.save-state.bad{display:inline;max-width:150px}}
.bp{--canvas:#0E1012;--surface:#171B1F;--raised:#242B33;--wash:#33200F;--ink:#F2F5F7;--muted:#949CA3;--disabled:#4A5158;--line:#2F373E;--accent:#F36D21;--accent-ink:#FF9455;--on-accent:#0E1012;--danger:#D24A3F;--ok:#34C759;--ok-wash:#12301E;--pending:#FF9500;--c-flow:#F36D21;--c-return:#5B9BEF;--c-set:#F2F5F7;--c-flame:#FF9500;--c-base:#3A434C;--c-hw:#B08CF0;--danger-wash:#3A1714;--c-open-wash:#16263D;--c-fsup:#E0B84A;--c-fret:#4FB3A0;
min-height:100%;background:var(--canvas);color:var(--ink);font:400 14px/1.5 Barlow,system-ui,sans-serif;font-variant-numeric:tabular-nums}
.bp.light{--canvas:#EFF1EE;--surface:#FFFFFF;--raised:#E4E7E2;--wash:#FFE4D4;--ink:#14171A;--muted:#636A65;--disabled:#A8ADA6;--line:#C7CCC6;--accent-ink:#C9560F;--on-accent:#FFFFFF;--danger:#C0392B;--ok:#147A4D;--ok-wash:#DFF7EB;--c-return:#2E6FE0;--c-set:#14171A;--c-flame:#D97A00;--c-base:#C9CEC8;--c-hw:#7A4FD0;--danger-wash:#FBE3E0;--c-open-wash:#E3ECFB;--c-fsup:#A8780A;--c-fret:#1F8A75}
.bp *,.bp *::before,.bp *::after{box-sizing:border-box}
.bp{container:page / inline-size}
.bp button,.bp input,.bp select{font-family:Barlow,system-ui,sans-serif;font-variant-numeric:tabular-nums}
.appbar{min-height:56px;display:flex;flex-wrap:wrap;align-items:center;gap:12px;padding:0 32px;border-bottom:1px solid var(--line)}
.mark{width:8px;height:8px;background:var(--accent);flex:none}
.appname{font:700 15px/1 Barlow}
.spacer{flex:1}
.id{font:500 12px/1.4 'Roboto Mono',monospace;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tabs{height:44px;display:flex;padding:0 32px;border-bottom:1px solid var(--line);overflow-x:auto}
.tabs button{height:100%;border:0;border-radius:0;background:transparent;color:var(--muted);padding:0 16px;font:600 14px/1 Barlow;cursor:pointer}
.tabs button:hover{color:var(--ink)}
.tabs button.active{color:var(--ink);box-shadow:inset 0 -2px 0 var(--accent)}
.btn{height:36px;padding:0 16px;display:inline-flex;align-items:center;gap:8px;border:1px solid var(--line);border-radius:2px;background:var(--raised);color:var(--ink);font:600 14px/1 Barlow;cursor:pointer;white-space:nowrap}
.btn.primary{background:var(--accent);border-color:var(--accent);color:var(--on-accent)}
.btn.quiet{background:transparent;border-color:transparent;color:var(--muted)}
.btn.sm{height:28px;padding:0 12px;font-size:13px}
.btn:focus-visible,.tabs button:focus-visible,.seg button:focus-visible,.bp input:focus-visible,.bp select:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
main{max-width:1180px;margin:0 auto;padding:32px;display:flex;flex-direction:column;gap:32px}
section{min-width:0}
.sl{font:600 11px/1 Barlow;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin-bottom:12px;height:14px;display:flex;align-items:center;gap:10px;white-space:nowrap;overflow:hidden}
.sl .est{letter-spacing:0;text-transform:none;font-weight:400;font-size:12px;overflow:hidden;text-overflow:ellipsis}
.band{border:1px solid var(--line);background:var(--surface)}
.band > * + *{border-top:1px solid var(--line)}
.band > .legend,.band > .chartnote{border-top:0}
.row{min-height:44px;display:flex;align-items:center;gap:12px;padding:8px 20px}
.row.tall{min-height:60px;padding:12px 20px}
.row.tall .grow{display:flex;flex-direction:column;gap:4px}
.row > .val{flex:none;text-align:right}
.row .grow{flex:1;min-width:0}
.row .sub{font:400 13px/1.4 Barlow;color:var(--muted)}
.row.selected{background:var(--wash);box-shadow:inset 3px 0 0 var(--accent)}
.status{flex:none;padding:5px 10px;border-radius:999px;font:600 11px/1 Barlow;letter-spacing:.12em;text-transform:uppercase}
.status.online{background:var(--ok-wash);color:var(--ok)}
.status.waiting{background:var(--wash);color:var(--pending)}
.status.offline{background:var(--raised);color:var(--muted)}
.grid{display:grid;gap:1px;background:var(--line);border:1px solid var(--line)}
.g4{grid-template-columns:repeat(4,minmax(0,1fr))}
.g5{grid-template-columns:repeat(5,minmax(0,1fr))}
.g2{grid-template-columns:repeat(2,minmax(0,1fr))}
.cell{background:var(--surface);padding:16px 20px;display:flex;flex-direction:column;gap:6px;min-width:0}
.lbl{font:600 11px/1 Barlow;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
.big{font:700 30px/1.1 Barlow}
.read{font:700 20px/1.2 Barlow}
.unit{font:600 15px/1 Barlow;color:var(--muted);margin-left:2px}
.small{font:400 13px/1.45 Barlow;color:var(--muted)}
.meter{height:6px;background:var(--raised);position:relative;margin-top:4px}
.meter > div{position:absolute;inset:0 auto 0 0;background:var(--accent)}
.split{display:flex;flex-wrap:wrap;align-items:stretch;gap:24px}
.split > *{flex:1 1 420px;min-width:0;display:flex;flex-direction:column}
.split > * > .band,.split > * > .grid,.split > * > .notlinked{flex:1}
.rq{display:grid;grid-template-columns:minmax(0,1fr) 64px 56px;align-items:center;gap:16px}
.rq .read{font-size:17px;text-align:right}
.rq .small{text-align:right}
.rrow{display:grid;grid-template-columns:minmax(0,1fr) 52px 64px 104px;align-items:center;gap:12px}
.rrow .name{min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rrow .t{text-align:right}
.status.dimpill{background:none;box-shadow:inset 0 0 0 1px var(--line);color:var(--muted)}
.rrow .status{justify-self:end;min-width:96px;text-align:center}
.chart{padding:16px 20px 12px}
.plot{position:relative;height:180px;margin-left:34px}
.plot svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
.ylab{position:absolute;left:-34px;width:28px;text-align:right;font:400 11px/1 Barlow;color:var(--muted);transform:translateY(-50%)}
.xax{display:flex;justify-content:space-between;margin:8px 0 0 34px;font:400 11px/1 Barlow;color:var(--muted)}
.mod{position:relative;height:48px;margin:10px 0 0 34px;background:var(--raised)}
.mod svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
.mod .ylab{font-size:10px}
.mod .minlab{position:absolute;right:4px;top:0;transform:translateY(-110%);font:400 11px/1 Barlow;color:var(--muted);white-space:nowrap}
.aktop{display:grid;grid-template-columns:190px 210px minmax(0,1fr);gap:28px;align-items:start;padding:18px 20px}
.akn{display:flex;flex-direction:column;gap:4px;min-width:0}
.akn .big{font:700 34px/1.1 Barlow;font-variant-numeric:tabular-nums}
.akn .big .unit{font:600 15px/1 Barlow;color:var(--muted);margin-left:3px}
.akn .big.ok{color:var(--ok)}
.akn .big.off{color:var(--pending)}
.aktext{display:flex;flex-direction:column;gap:8px;min-width:0;padding-top:4px}
.akbar{position:relative;height:12px;background:var(--raised)}
.akbar .band{position:absolute;top:0;bottom:0;background:var(--ok);opacity:.3}
.akbar .mark{position:absolute;top:-4px;bottom:-4px;width:3px;margin-left:-1px;background:var(--ok)}
.akbar .mark.off{background:var(--pending)}
.akscale{display:flex;justify-content:space-between;font:400 12px/1 Barlow;color:var(--muted)}
.aknow{font:400 14px/1.5 Barlow}
.aknow .status{margin-right:6px;vertical-align:1px}
.mut{color:var(--muted)}
.akhead{border-top:1px solid var(--line)}
.akhead{display:flex;align-items:center;justify-content:space-between;gap:12px}
.aksum{font:400 12px/1 Barlow;color:var(--muted)}
.akstep{border-top:1px solid var(--line)}
.akrow{display:grid;grid-template-columns:112px minmax(0,1fr) 14px;gap:12px;align-items:center;width:100%;min-height:48px;padding:7px 20px;border:0;background:transparent;color:var(--ink);text-align:left;cursor:pointer;font:inherit}
.akrow:hover{background:rgba(127,127,127,.06)}
.akrow:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
.akrow .tv{display:flex;flex-direction:column;gap:1px;min-width:0}
.akrow .t{font:500 11px/1.3 'Roboto Mono',monospace;color:var(--muted)}
.akrow .v{font:700 14px/1.3 Barlow;font-variant-numeric:tabular-nums;white-space:nowrap}
.akrow .s{font:400 13px/1.4 Barlow;color:var(--ink);opacity:.85;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.akrow svg{transition:transform .15s}
.akrow[aria-expanded="true"] svg{transform:rotate(180deg)}
.akrow .v.ok{color:var(--ok)}
.akrow .v.up,.akrow .v.warn{color:var(--pending)}
.akrow .v.mem{color:var(--c-return)}
.akwhy{padding:0 20px 10px 144px;font:400 13px/1.45 Barlow;color:var(--muted)}
.akmore{display:flex;justify-content:flex-end;border-top:1px solid var(--line);padding:2px 8px}
.akmore button{min-height:44px;padding:0 12px;border:0;background:transparent;color:var(--accent-ink);font:600 13px/1 Barlow;cursor:pointer}
.akdot{position:absolute;z-index:4;width:24px;height:24px;margin:-12px 0 0 -12px;padding:0;border:0;background:transparent;cursor:pointer;display:grid;place-items:center}
.akdot i{display:block;width:8px;height:8px;border-radius:50%;background:var(--c-set);box-shadow:0 0 0 2px var(--surface)}
.akdot.ok i{background:var(--ok)}
.akdot.up i,.akdot.warn i{background:var(--pending)}
.akdot.mem i{background:var(--c-return)}
.akdot.on i{width:12px;height:12px;box-shadow:0 0 0 2px var(--surface),0 0 0 4px var(--accent-ink)}
.akdot:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
.akgroup{border-top:1px solid var(--line);min-height:36px;padding-top:14px}
.akrules{margin:0;padding:4px 20px 16px 44px;display:flex;flex-direction:column;gap:8px;font:400 14px/1.5 Barlow}
.akrules li::marker{color:var(--accent);font-weight:600}
@container page (max-width:760px){.aktop{grid-template-columns:1fr 1fr;gap:16px;padding:14px 16px}.aktext{grid-column:1 / -1}.akn .big{font-size:28px}.akrow{grid-template-columns:104px minmax(0,1fr) 14px;padding:7px 16px}.akwhy{padding:0 16px 10px 132px}.akrules{padding-left:36px;padding-right:16px}}
.disc{width:100%;display:flex;align-items:center;gap:12px;min-height:48px;padding:10px 16px;border:0;border-top:1px solid var(--line);background:transparent;color:var(--ink);font:600 14px/1.3 Barlow;text-align:left;cursor:pointer}
.disc .chev{margin-left:auto;color:var(--muted);font:400 13px/1 Barlow}
.disc:hover{background:var(--raised)}
.disc:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
.lg{display:inline-flex;align-items:center;gap:6px;background:none;border:1px solid var(--line);border-radius:2px;padding:4px 8px;color:var(--muted);font:400 12px/1 Barlow;cursor:pointer}
.lg-hint{align-self:center}
.lg.off{opacity:.55;text-decoration:line-through}
.lg:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.chartnote{padding:0 20px 14px}
.flame{display:flex;height:10px;margin:10px 0 0 34px;background:var(--raised)}
.flame > div{flex:1}
.flame > div.on{background:var(--c-flame)}
.legend{display:flex;flex-wrap:wrap;gap:16px;padding:0 20px 14px;font:400 12px/1 Barlow;color:var(--muted)}
.legend span{display:inline-flex;align-items:center;gap:6px}
.sw{width:14px;height:3px;display:inline-block}
.sw.box{height:10px;width:10px}
.loops{display:flex;gap:4px}
.loops > div{width:22px;height:22px;display:flex;align-items:center;justify-content:center;font:500 11px/1 'Roboto Mono',monospace;background:var(--raised);color:var(--muted)}
.loops > div.open{background:var(--c-return);color:#0E1012}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:2px;overflow:hidden}
.seg button{height:32px;border:0;border-right:1px solid var(--line);background:var(--surface);color:var(--muted);padding:0 14px;font:600 13px/1 Barlow;cursor:pointer}
.seg button:last-child{border-right:0}
.seg button.on{background:var(--accent);color:var(--on-accent)}
.toolbar{display:flex;flex-wrap:wrap;align-items:center;gap:12px}
.dd{position:relative;display:inline-block}
.dd-btn{height:36px;padding:0 32px 0 12px;background:var(--canvas);border:1px solid var(--line);border-radius:2px;font:500 14px/1 Barlow,sans-serif;color:var(--ink);position:relative;white-space:nowrap;cursor:pointer;text-align:left}
.dd-btn::after{content:'▾';position:absolute;right:12px;top:50%;transform:translateY(-50%);color:var(--muted)}
.dd.open .dd-btn,.dd-btn:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.dd.disabled .dd-btn{opacity:.45;cursor:default}
.dd-scrim{position:fixed;inset:0;z-index:19}
.dd-menu{position:absolute;top:calc(100% + 4px);left:0;min-width:100%;z-index:20;background:var(--raised);border:1px solid var(--line);border-radius:2px;padding:4px 0;box-shadow:0 8px 24px rgba(0,0,0,.35)}
.bp.light .dd-menu{box-shadow:0 8px 24px rgba(0,0,0,.12)}
.dd-opt{display:flex;align-items:center;gap:12px;height:36px;padding:0 16px 0 36px;position:relative;color:var(--ink);white-space:nowrap;cursor:pointer}
.dd-opt:hover{background:var(--surface)}
.dd-opt.on{background:var(--wash);box-shadow:inset 3px 0 0 var(--accent)}
.dd-opt.on::before{content:'✓';position:absolute;left:14px;color:var(--accent-ink)}
.dd-opt .meta{margin-left:auto;color:var(--muted);font:500 12px/1 'Roboto Mono',monospace}
.check{display:inline-flex;align-items:center;gap:8px;font:400 13px/1 Barlow;color:var(--ink);cursor:pointer}
.check input{width:16px;height:16px;accent-color:#F36D21;margin:0}
.delta{font:600 12px/1 Barlow}
.delta.good{color:var(--ok)}
.delta.bad{color:var(--danger)}
.bars{display:flex;align-items:flex-end;gap:10px;height:160px;margin-left:34px;position:relative}
.bars .day{flex:1;display:flex;align-items:flex-end;justify-content:center;gap:3px;height:100%}
.bars .b{width:40%;max-width:22px}
.bars .b.cur{background:var(--accent)}
.bars .b.base{background:var(--c-base)}
.days{display:flex;gap:10px;margin:8px 0 0 34px;font:400 11px/1 Barlow;color:var(--muted)}
.days > div{flex:1;text-align:center}
.hrow{display:grid;grid-template-columns:110px minmax(0,1fr) 64px;align-items:center;gap:12px;padding:8px 20px}
.burns{padding:12px 0}
.burns .note{padding:8px 20px 4px}
.htrack{display:flex;flex-direction:column;gap:3px}
.htrack > div{height:10px}
.stack{display:flex;flex-direction:column-reverse;width:46%;max-width:28px}
.form{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;padding:20px}
.field{display:flex;flex-direction:column;gap:6px;min-width:0}
.field .fl{font:600 12px/1 Barlow;color:var(--muted)}
.field .hint{font:400 12px/1.5 Barlow;color:var(--muted)}
.inp{height:36px;padding:0 10px;border:1px solid var(--line);border-radius:2px;background:var(--canvas);color:var(--ink);font:400 14px/1 Barlow;width:100%}
.inpu{display:flex;align-items:center;gap:8px}
.inpu .inp{width:96px}
.notlinked{display:flex;align-items:center;gap:12px;padding:14px 20px;border:1px dashed var(--line);color:var(--muted);font:400 13px/1.4 Barlow}
/* Info helper: a 20 px "i" after any code or term; tap opens an explanation. Shared spec across Boiler, UFH and Room Thermostat. */
.info-wrap{position:relative;display:inline-flex;align-items:center;vertical-align:middle;margin-left:6px;flex:none}
.info{position:relative;width:20px;height:20px;padding:0;border:1px solid var(--line);border-radius:50%;background:transparent;color:var(--muted);font:600 12px/1 Barlow,sans-serif;display:inline-flex;align-items:center;justify-content:center;cursor:pointer;flex:none}
.info::before{content:'';position:absolute;inset:-12px}
.info:hover{color:var(--ink);border-color:var(--muted)}
.info:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.info-pop{position:absolute;top:calc(100% + 8px);left:-8px;z-index:20;width:max-content;max-width:min(300px,calc(100vw - 32px));background:var(--raised);border:1px solid var(--line);border-radius:2px;padding:12px 14px;box-shadow:0 8px 24px rgba(0,0,0,.35);font:400 13px/1.45 Barlow,sans-serif;color:var(--ink);letter-spacing:0;text-transform:none;white-space:normal;text-align:left}
.bp.light .info-pop{box-shadow:0 8px 24px rgba(0,0,0,.12)}
.info-pop.r{left:auto;right:-8px}
.info-pop b{display:block;font:600 14px/1.3 Barlow,sans-serif;margin-bottom:4px}
.codeline{display:flex;align-items:center}
.code{flex:none;font:500 13px/1 'Roboto Mono',monospace;color:var(--ink)}
.status.critical{background:var(--danger-wash);color:var(--danger)}
.status.sev{min-width:84px;text-align:center}
.fault{border:1px solid var(--line);background:var(--surface);box-shadow:inset 3px 0 0 var(--danger);padding:16px 20px;display:flex;flex-direction:column;gap:10px}
.fhead{display:flex;flex-wrap:wrap;align-items:center;gap:12px}
.frow{display:grid;grid-template-columns:96px minmax(0,1fr);gap:12px;align-items:baseline}
.pause{color:var(--pending);display:flex;align-items:center}
.kpinote{margin-top:10px}
.log{align-items:flex-start}
.log .time{flex:none;width:44px;padding-top:2px;font:500 13px/1.4 'Roboto Mono',monospace;color:var(--muted)}
.log .src{flex:none;width:120px;text-align:right;padding-top:2px}
.ctr{display:grid;grid-template-columns:minmax(0,1fr) 96px 96px;gap:12px}
.ctr .v{text-align:right}
.ctr .nm{display:flex;align-items:center;min-width:0}
.ref .code{width:44px}
.ref .tag{flex:none;width:96px;text-align:right}
.dim{opacity:.5;pointer-events:none}
@container page (max-width:760px){
 .appbar,.tabs{padding-left:16px;padding-right:16px}
 main{padding:20px 16px;gap:24px}
 .row,.row.tall{padding-left:16px;padding-right:16px}
 .rrow{grid-template-columns:minmax(0,1fr) 44px 52px 88px;gap:8px}
 .rrow .status{min-width:84px}
 .rq{gap:12px}
 .split{gap:24px}
 .split > *{flex-basis:100%}
 .toolbar .spacer{flex-basis:100%;height:0}
 .g4,.g5{grid-template-columns:repeat(2,minmax(0,1fr))}
 .g5 > :last-child:nth-child(odd){grid-column:span 2}
 .form{grid-template-columns:minmax(0,1fr)}
 .cell{padding:14px 16px}
 .big{font-size:26px}
 .hrow{grid-template-columns:76px minmax(0,1fr) 56px;padding:8px 16px}
 .burns .note{padding:8px 16px 4px}
 .chart{padding:14px 16px 10px}
 .hide-sm{display:none}
 .fault{padding:14px 16px}
 .frow{grid-template-columns:minmax(0,1fr)}
 .ctr{grid-template-columns:minmax(0,1fr) 72px 72px}
 .log .src{display:none}
 .ref .tag{width:auto}
}

.bc{--gl:34px;--gr:84px;padding:16px 20px 12px}
.bc-top{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px;margin-bottom:10px}
.bc-top .small{flex:1 1 260px;min-width:0}
.bc-read{display:flex;flex-wrap:wrap;align-items:center;gap:6px 14px;min-height:40px;padding:8px 12px;background:var(--canvas);border:1px solid var(--line);margin-bottom:14px;font:400 13px/1.3 Barlow}
.bc-t{font:500 13px/1 'Roboto Mono',monospace;color:var(--ink)}
.bc-lbl{color:var(--ink)}
.bc-v{display:inline-flex;align-items:center;gap:6px;color:var(--muted);white-space:nowrap}
.bc-v b{color:var(--ink);font-weight:600;font-variant-numeric:tabular-nums}
.bc-stack{position:relative}
.bc-pt{font:600 10px/1 Barlow;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);margin:0 0 6px var(--gl)}
.bc-p{position:relative;margin:0 var(--gr) 16px var(--gl)}
.bc-p svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
.bc-rl{position:absolute;left:calc(100% + 8px);transform:translateY(-50%);font:600 11px/1 Barlow;white-space:nowrap;font-variant-numeric:tabular-nums}
.bc-ref{position:absolute;left:6px;transform:translateY(-130%);font:400 10px/1 Barlow;color:var(--muted);white-space:nowrap;pointer-events:none}
.bc-pl{position:absolute;top:3px;font:400 10px/1 Barlow;color:var(--muted);white-space:nowrap;pointer-events:none}
.bc-note{margin:-10px var(--gr) 16px var(--gl)}
.bc-x{position:absolute;top:0;bottom:0;width:0;border-left:1px dashed var(--ink);opacity:.6;pointer-events:none;z-index:2}
.bc-snap{position:absolute;top:0;bottom:0;left:var(--gl);right:var(--gr);display:flex;z-index:3}
.bc-snap button{flex:1;min-width:0;border:0;background:transparent;padding:0;cursor:crosshair}
.bc-snap button:hover{background:rgba(127,127,127,.08)}
.bc-snap button:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
.bc-ev{position:relative;height:28px;margin:0 var(--gr) 0 var(--gl);border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.evw{position:absolute;top:50%;width:12px;height:12px;margin:-6px 0 0 -6px;display:block}
.evm{display:block;width:12px;height:12px;padding:0;border:2px solid var(--surface);transform:rotate(45deg);cursor:pointer;position:relative}
.evm::before{content:'';position:absolute;inset:-12px}
.evm:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.evm.k-flow{background:var(--c-flow)}
.evm.k-loop{background:var(--c-fret)}
.evm.k-hw{background:var(--c-hw)}
.evw .info-pop{top:calc(100% + 10px)}
.bc-xax{position:relative;height:14px;margin:8px var(--gr) 0 var(--gl);font:400 11px/1 Barlow;color:var(--muted)}
.bc-xax span{position:absolute;top:0;white-space:nowrap}
.sw.dash{background:none;border-top:2px dashed var(--c-set);height:0}
.sw.tint{background:var(--muted);opacity:.35}
.sw.dia{width:9px;height:9px;transform:rotate(45deg)}
@container page (max-width:760px){
 .bc{--gr:62px;padding:14px 12px 10px}
 .bc-rl{font-size:10px}
 .bc-xax span.m{display:none}
}

/* ===== phone patterns (shared by all modules) ===== */
@container page (max-width:760px){
 .sl{height:auto;min-height:14px;white-space:normal;flex-wrap:wrap;row-gap:4px}
 .sl .est{line-height:1.4}
 .status{white-space:nowrap}
 .appbar{flex-wrap:nowrap;gap:8px}
 .appname{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
 .appbar .btn{flex:none}
 .row{flex-wrap:wrap}
 .row > .grow{flex:1 1 220px}
 .row.tall:has(> .status.sev){display:grid;grid-template-columns:minmax(0,1fr) auto;column-gap:12px;row-gap:6px;align-items:center}
 .row.tall:has(> .status.sev) > .status.sev{grid-column:1;grid-row:1;justify-self:start;min-width:0}
 .row.tall:has(> .status.sev) > .grow{grid-column:1 / -1;grid-row:2}
 .row.tall:has(> .status.sev) > :not(.status):not(.grow){grid-column:2;grid-row:1;justify-self:end}

 .rrow{grid-template-columns:auto auto minmax(0,1fr);row-gap:6px}
 .rrow .name{grid-column:1 / -1;white-space:normal}
 .rrow .status{min-width:0}
}

:host{display:block;height:100%}
.bp{min-height:100%;overflow-x:clip}
.appbar{min-height:calc(56px + env(safe-area-inset-top, 0px));padding-top:env(safe-area-inset-top, 0px)}
main{padding-bottom:calc(40px + env(safe-area-inset-bottom, 0px))}
/* ===== phone header ("Module header" design, as on NSPanel Companion) =====
   On a desk nothing here shows: ☰ is hidden and the save bar sits in the header as it always has. */
.save-bar{display:flex;align-items:center;gap:12px}
.bar-icon,.bar-action > svg{display:none}
@container page (max-width:760px){
 /* One line: ☰ (or ‹ on a sub-page), the name, its status and at most one icon. The actions used
    to share it, and the name was cut down to its first three letters to make room for them. The
    notch's inset goes on top of the 52px, not instead of any of it. */
 .appbar{min-height:calc(52px + env(safe-area-inset-top, 0px));padding:env(safe-area-inset-top, 0px) 8px 0;gap:4px;flex-wrap:nowrap}
 .bar-icon{display:flex;align-items:center;justify-content:center;flex:none;width:44px;height:44px;padding:0;border:0;border-radius:2px;background:transparent;color:var(--ink);cursor:pointer}
 .bar-icon:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
 .appbar .mark{margin-right:6px}
 .appname{font:700 18px/1.2 Barlow;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
 .appbar .status{padding:4px 8px;margin-left:4px}
 /* The header and the tabs stay at the top together: a bar with nothing under it reads as
    detached. 96px plus the notch, always. */
 .chrome{position:sticky;top:0;z-index:10;background:var(--canvas)}
 /* Save and Revert leave the header for the bottom of the screen, and only while there is
    something to save, something just saved or a problem to show. The page keeps room under its
    last row for the bar while it is there. */
 .save-bar{position:fixed;left:0;right:0;bottom:0;z-index:10;gap:8px;padding:10px 16px calc(10px + env(safe-area-inset-bottom, 0px));background:var(--surface);border-top:1px solid var(--line)}
 .save-bar.idle{display:none}
 .save-bar .save-state,.save-bar .save-state.ok,.save-bar button.save-state.bad{display:block;flex:1;min-width:0;max-width:none;font-size:14px;text-align:left;white-space:normal}
 .save-bar .btn{flex:none;height:44px}
 /* A class, not :has(): WebKit left the padding as it was when the bar came and went. */
 .bp.save-room main{padding-bottom:calc(88px + env(safe-area-inset-bottom, 0px))}
 /* A guide or setup: ‹ in the place of ☰, and "UNDERFLOOR HEATING" over the page's name. */
 .appbar > .back{display:none}
 .appbar .crumb{flex-direction:column;align-items:flex-start;gap:2px;min-width:0}
 .appbar .crumb a{font:600 11px/1 Barlow;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);white-space:nowrap}
 .appbar .crumb .sep{display:none}
 .appbar .crumb .appname{display:block;font:700 18px/1.15 Barlow;max-width:100%}
 /* Set up becomes an icon with its name kept for a screen reader. */
 .bar-action{width:44px;height:44px;padding:0;justify-content:center;flex:none;border:0;background:transparent;color:var(--muted)}
 .bar-action > svg{display:block}
 .bar-label{display:none}
}
.info-pop.r{left:auto;right:-8px}
.tog{flex:none;display:inline-flex;align-items:center;gap:10px;background:none;border:0;padding:0;cursor:pointer;color:var(--ink);font:600 13px/1 Barlow}
.tog .track{position:relative;width:44px;height:26px;border-radius:13px;background:var(--raised);border:1px solid var(--line);transition:background .15s}
.tog .track::after{content:"";position:absolute;top:2px;left:2px;width:20px;height:20px;border-radius:50%;background:var(--muted);transition:transform .15s,background .15s}
.tog.on .track{background:var(--accent);border-color:var(--accent)}
.tog.on .track::after{transform:translateX(18px);background:var(--on-accent)}
.tog:focus-visible .track{outline:2px solid var(--accent);outline-offset:2px}
.confirm{display:flex;flex-wrap:wrap;align-items:center;gap:12px;padding:14px 20px;background:var(--wash)}
.confirm .grow{flex:1 1 220px}
.cmpnote{margin:-8px 0 0;max-width:760px}
.charthint{color:var(--muted);font:400 12px/1.4 Barlow;margin-left:auto}
.bc-stack{touch-action:pan-y;cursor:grab}
.bc-ctl{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.seg.zoom button{min-width:36px;font-size:16px;padding:0 10px}
.seg.zoom button:disabled{color:var(--disabled);cursor:default}
.bc-stack.dragging{cursor:grabbing}
.daysscroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
.daysscroll .chart{min-width:calc(var(--n) * 30px)}
.day.est .stack{opacity:.45}
.day.takeover{box-shadow:-1px 0 0 0 var(--accent-ink)}
.empty{padding:20px 16px;color:var(--muted)}
@container page (max-width:760px){.bc-xax span.alt{display:none}.row.ref > .grow{flex:1 1 0}}
.askrow{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
.ask{display:inline-flex;align-items:center;height:24px;padding:0 10px;border-radius:2px;background:var(--wash);color:var(--accent-ink);font:600 13px/1 Barlow,sans-serif}
.ask.none{background:var(--raised);color:var(--muted)}
.loops .lt{width:28px;height:28px;display:flex;align-items:center;justify-content:center;border:0;border-radius:2px;font:500 12px/1 'Roboto Mono',monospace;background:var(--raised);color:var(--muted);cursor:pointer}
.loops .lt.open{background:var(--c-return);color:#0E1012}
.loops .info-wrap{margin-left:0}
.hatched{background-image:repeating-linear-gradient(45deg,transparent 0 3px,rgba(255,255,255,.18) 3px 5px)}
.pbar{gap:10px}
.pgroup{position:relative;display:inline-flex;gap:4px;align-items:center;min-width:0}
.pnav{width:36px;padding:0;justify-content:center;font-size:16px}
.pnav:disabled{color:var(--disabled);cursor:default}
.pbtn{min-width:0;font-weight:600;overflow:hidden;text-overflow:ellipsis}
.rpanel{position:absolute;top:calc(100% + 8px);left:0;z-index:30;display:grid;width:max-content;grid-template-columns:220px auto;background:var(--surface);border:1px solid var(--line);box-shadow:0 8px 24px rgba(0,0,0,.35);max-width:calc(100vw - 32px)}
.rpresets{display:flex;flex-direction:column;padding:8px;border-right:1px solid var(--line);gap:2px}
.rptitle{font:600 11px/1 Barlow,sans-serif;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);padding:8px 10px 6px}
.rpresets button{display:flex;flex-direction:column;align-items:flex-start;gap:2px;text-align:left;padding:8px 10px;border:0;border-radius:2px;background:none;color:var(--ink);font:400 14px/1.2 Barlow,sans-serif;cursor:pointer}
.rpresets button .meta{font-size:12px;color:var(--muted)}
.rpresets button.on{background:var(--wash);box-shadow:inset 3px 0 0 var(--accent)}
.rpresets button:disabled{color:var(--disabled);cursor:default}
.rpresets button:disabled .meta{color:var(--disabled)}
.rcals{display:flex;flex-direction:column;min-width:0}
.rmonths{display:flex;gap:24px;padding:16px 20px}
.rmh{display:flex;align-items:center;justify-content:space-between;gap:8px;font:600 14px/1 Barlow,sans-serif;margin-bottom:12px;min-height:28px}
.rmh button{width:28px;height:28px;border:0;background:none;color:var(--ink);font-size:16px;cursor:pointer;border-radius:2px}
.rmh button:disabled{visibility:hidden}
.rmonth.second .rmh button[data-v="-1"]{visibility:hidden}
.rgrid{display:grid;grid-template-columns:repeat(7,36px);gap:2px}
.rgrid .dow{font:600 11px/1 Barlow,sans-serif;color:var(--muted);text-align:center;padding:6px 0}
.rgrid button{height:36px;border:0;background:none;color:var(--ink);font:400 14px/1 Barlow,sans-serif;cursor:pointer;border-radius:2px;font-variant-numeric:tabular-nums}
.rgrid button.in{background:var(--wash)}
.rgrid button.end{background:var(--accent);color:var(--on-accent);font-weight:700}
.rgrid button.today{box-shadow:inset 0 0 0 1px var(--line)}
.rgrid button:disabled{color:var(--disabled);cursor:default}
.rgrid .blank{visibility:hidden}
.rfoot{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:12px 20px;border-top:1px solid var(--line)}
.rfoot .small{min-width:0;flex:1 1 180px}
@container page (max-width:760px){
 .pbar{flex-wrap:wrap}
 .rpanel{position:fixed;left:0;right:0;top:auto;bottom:0;width:auto;max-width:none;max-height:88vh;overflow:auto;grid-template-columns:1fr;border-radius:12px 12px 0 0;padding-bottom:env(safe-area-inset-bottom, 0px)}
 .rpresets{flex-direction:row;flex-wrap:wrap;border-right:0;border-bottom:1px solid var(--line);gap:6px}
 .rptitle{width:100%}
 .rpresets button{border:1px solid var(--line);padding:8px 12px}
 .rpresets button .meta{display:none}
 .rmonths{justify-content:center;padding:16px}
 .rmonth.first{display:none}
 .rmonth.second .rmh button[data-v="-1"]:not(:disabled){visibility:visible}
 .pgroup .dd-scrim{background:rgba(0,0,0,.5);z-index:29}
 .rmonth{flex:1;max-width:420px}
 .rgrid{grid-template-columns:repeat(7,minmax(36px,1fr))}
 .rfoot{padding:12px 16px}
}
.row .act{flex:none;width:96px;display:flex;justify-content:flex-end}
.g3{grid-template-columns:repeat(3,minmax(0,1fr))}
/* loops */
.lhead,.lrow{display:grid;grid-template-columns:36px minmax(0,1.6fr) 132px 72px 80px minmax(0,1fr) 176px;align-items:center;gap:16px;padding:0 16px}
.lhead{min-height:36px;font:600 11px/1 Barlow;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
.lrow{min-height:64px;padding-top:12px;padding-bottom:12px}
.lname .small{margin-top:4px}
.lrow.isopen{box-shadow:inset 3px 0 0 var(--c-return)}
.idx{font:500 12px/1 'Roboto Mono',monospace;color:var(--muted)}
.lname{min-width:0}
.lname .nm{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lname .nm.unmapped{color:var(--muted)}
.num{text-align:right}
.rt{text-align:right}
.lrow.lgroup .nm{font-weight:600}
.lrow.member{min-height:44px;padding-top:8px;padding-bottom:8px}
.lrow.member .lname{padding-left:14px;border-left:1px solid var(--line)}
.lrow.member .lname .small:empty{display:none}
.srow{display:grid;grid-template-columns:36px minmax(0,1fr) 240px 112px;align-items:center;gap:16px;padding:10px 16px;min-height:44px}
.srow .val{text-align:right;min-width:0}
.srow .rolec{display:flex;justify-content:flex-end}
.srow .status{min-width:96px;text-align:center}
.row .lidx{width:40px;flex:none}
.lname.why{cursor:pointer}
.lname.why:hover .nm{text-decoration:underline;text-decoration-color:var(--muted);text-underline-offset:3px}
.lname.why:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.lwhy{background:var(--canvas);padding:6px 16px 14px 68px}
.lwhy .lh{font:600 11px/1 Barlow;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);padding:10px 0 8px}
.wck{display:grid;grid-template-columns:150px minmax(0,1fr);gap:4px 16px;padding:8px 12px;border-left:2px solid var(--line)}
.wck + .wck{margin-top:2px}
.wck .k,.wck .v{font:400 13px/1.45 Barlow;color:var(--muted);min-width:0}
.wck .k{font-weight:500}
.wck.pass .v::before{content:"✓ ";color:var(--ok)}
.wck.says .k,.wck.says .v{color:var(--ink)}
.wck.decides{border-left-color:var(--accent);background:var(--wash)}
.wck.decides .k,.wck.decides .v{color:var(--ink)}
.wck .tag{display:inline-block;font:600 10px/1 Barlow;letter-spacing:.12em;text-transform:uppercase;color:var(--accent-ink);margin-left:8px;vertical-align:1px}
.wck.skipped .v{text-decoration:line-through;text-decoration-color:var(--muted)}
.wck.skipped .v span{text-decoration:none;display:inline-block}
.lwhy .res{padding:12px 12px 2px;font:600 14px/1.4 Barlow}
.lwhy .res .small{font-weight:400;margin-left:8px}
.applied{background:var(--ok-wash);padding:12px 20px;display:flex;gap:12px;align-items:flex-start}
.applied .dot{width:8px;height:8px;border-radius:50%;background:var(--ok);margin-top:7px;flex:none}
@container page (max-width:760px){.lwhy{padding-left:16px}.wck{grid-template-columns:minmax(0,1fr)}}
.share{height:4px;background:var(--raised);margin:6px 0 0 auto;width:100%}
.share > div{height:100%;background:var(--c-return)}
/* timeline */
.tl{padding:16px 20px 12px}
.tlrow{display:grid;grid-template-columns:170px minmax(0,1fr) 52px;align-items:center;gap:12px;min-height:26px}
.tlhead{font:600 11px/1 Barlow;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);padding:10px 0 6px}
.tlhead:first-child{padding-top:2px}
.tlstrip{display:flex;height:16px;background:var(--raised);gap:1px}
.tlstrip > div{flex:1}
.tlstrip > div.on{background:var(--c-return)}
.tlstrip > div.half{background:var(--c-open-wash)}
.tlax{display:flex;justify-content:space-between;margin:8px 52px 0 182px;font:400 11px/1 Barlow;color:var(--muted)}
.tbl{width:100%;border-collapse:collapse}
.tbl th,.tbl td{padding:10px 16px;text-align:right;border-top:1px solid var(--line);font:400 14px/1.3 Barlow}
.tbl th{font:600 11px/1 Barlow;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);border-top:0}
.tbl th:first-child,.tbl td:first-child{text-align:left}
.scroll{overflow-x:auto}
/* info helper */
.iw{position:relative;display:inline-flex;vertical-align:middle;margin-left:6px}
/* loops: action column, roles */
.lrow .act{display:flex;justify-content:flex-end}
.role{display:inline-block;margin-left:8px;font:600 10px/1 Barlow;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.role.lead{color:var(--c-return)}
.lrow.paused{box-shadow:inset 3px 0 0 var(--disabled)}
.lrow.unknown{box-shadow:inset 3px 0 0 var(--pending)}
.cell.warn{box-shadow:inset 3px 0 0 var(--pending)}
.cell.warn .big{color:var(--pending)}
.status.error{background:var(--danger-wash);color:var(--danger)}
.status.warn{background:var(--wash);color:var(--pending)}
.status.crit{background:var(--danger-wash);color:var(--danger)}
.lrow .act .seg{align-self:center}
/* diagnostics, log */
.drow{display:grid;grid-template-columns:96px minmax(0,1fr) auto;align-items:center;gap:16px;padding:10px 16px;min-height:52px}
.drow .status{text-align:center}
.drow .grow > div + div{margin-top:2px}
.log .w > div + div{margin-top:2px}
/* settings: loops, order, floors */
.vrow{display:grid;grid-template-columns:36px minmax(0,1fr) 248px 168px;align-items:center;gap:16px;padding:10px 16px;min-height:56px}
.vrow .inp{max-width:320px}
.vhead{display:grid;grid-template-columns:36px minmax(0,1fr) 248px 168px;align-items:center;gap:16px;padding:0 16px;min-height:36px;font:600 11px/1 Barlow;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
.vhead .iw{margin-left:4px}
.orow{display:grid;grid-template-columns:36px minmax(0,1fr) auto;align-items:center;gap:16px;padding:8px 16px;min-height:48px}
.ord{display:inline-flex;gap:4px}
.ord .btn{width:36px;padding:0;justify-content:center}
.ord .btn.off{color:var(--disabled);cursor:default}
@container page (max-width:760px){.lrow .act{grid-column:2 / -1;justify-content:flex-start}.drow{grid-template-columns:minmax(0,1fr) auto;row-gap:6px}.drow .status{justify-self:start;grid-column:1 / -1}.vrow{grid-template-columns:28px minmax(0,1fr);row-gap:8px}.vrow > :nth-child(n+3){grid-column:2 / -1}.vhead{display:none}.g4,.g3{grid-template-columns:repeat(2,minmax(0,1fr))}.chart,.tl{padding:14px 16px 10px}.lhead{display:none}.lrow{grid-template-columns:28px minmax(0,1fr) auto;row-gap:4px;padding:12px 16px}.lrow .share{margin-left:0;max-width:120px}.row .act{width:auto}.lrow .num,.lrow .rt{grid-column:2 / -1;text-align:left}.srow{grid-template-columns:28px minmax(0,1fr) auto;row-gap:4px}.srow .val{grid-column:2 / -1;grid-row:2;text-align:left}.srow .rolec{grid-column:3;grid-row:1}.row .lidx{width:28px}.tlrow{grid-template-columns:84px minmax(0,1fr) 40px}.tlax{margin:8px 40px 0 96px}}
.lmeta{display:none}
.crumb{display:flex;align-items:center;gap:10px}
.back{display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;margin-left:-6px;border:1px solid var(--line);border-radius:2px;background:transparent;color:var(--ink);font:500 20px/1 Barlow,sans-serif;cursor:pointer;flex:none}.back:hover{border-color:var(--muted)}
.crumb a{font:400 13px/1 Barlow;color:var(--accent-ink);text-decoration:none}
.crumb a:hover{text-decoration:underline}
.crumb .sep{font:400 13px/1 Barlow;color:var(--disabled)}
.btn:focus-visible,.seg button:focus-visible,.bp input:focus-visible,.bp select:focus-visible,.step:focus-visible,.chip:focus-visible,.lrow:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.col-pill{flex:none;width:96px;display:flex;justify-content:flex-end}
.col-read{flex:none;width:96px;text-align:right;font:700 17px/1.2 Barlow;white-space:nowrap}
.col-act{flex:none;width:84px;display:flex;justify-content:flex-end}
.col-acts{flex:none;min-width:160px;display:flex;gap:8px;justify-content:flex-end;align-items:center}
.notice{padding:12px 20px;border:1px solid var(--line);background:var(--wash);font:400 13px/1.5 Barlow;display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.notice.error{background:var(--danger-wash);border-color:var(--danger)}
.notice.plain{background:var(--surface)}
.notice .grow{flex:1 1 260px;min-width:0}
/* setup route */
.wrap{max-width:1180px;margin:0 auto;padding:32px;display:grid;grid-template-columns:264px minmax(0,1fr);gap:32px;align-items:start}
.rail{min-width:0;position:sticky;top:24px}
.content{min-width:0;display:flex;flex-direction:column;gap:32px}
.content > section{min-width:0}
.step{width:100%;min-height:60px;display:flex;align-items:center;gap:12px;padding:10px 16px;border:0;background:transparent;color:var(--ink);text-align:left;cursor:pointer;font:400 14px/1.3 Barlow}
.step:hover{background:var(--raised)}
.step.current{background:var(--wash);box-shadow:inset 3px 0 0 var(--accent)}
.step .num{width:24px;height:24px;flex:none;display:flex;align-items:center;justify-content:center;font:500 12px/1 'Roboto Mono',monospace;background:var(--raised);color:var(--muted)}
.step.current .num{color:var(--accent-ink)}
.step.done .num{background:var(--ok-wash);color:var(--ok)}
.step .name{font:600 14px/1.2 Barlow}
.step .sub{font:400 12px/1.3 Barlow;color:var(--muted)}
.head{display:flex;flex-direction:column;gap:6px}
.head{margin-top:-4px}
.head .t{font:700 22px/1.2 Barlow}
.head .d{font:400 14px/1.5 Barlow;color:var(--muted);max-width:640px}
.footer{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding-top:20px;border-top:1px solid var(--line)}
.chips{display:flex;flex-wrap:wrap;gap:8px;padding:20px}
.chip{height:36px;padding:0 14px;display:inline-flex;align-items:center;gap:8px;border:1px solid var(--line);border-radius:2px;background:var(--surface);color:var(--ink);font:600 13px/1 Barlow;cursor:pointer}
.chip .cnt{font:400 12px/1 Barlow;color:var(--muted)}
/* multi-select: several chips can be on, so "on" is wash + tick, never the accent fill */
.chip.on{background:var(--wash);color:var(--ink)}
.chip.on::before{content:'✓';color:var(--accent-ink);font-weight:700}
.chip .cnt.warn{color:var(--pending)}
.slrow .sstack{display:flex;flex-direction:column;gap:4px;flex:1;min-width:0}
.slrow .sub{font:400 12px/1.4 Barlow;color:var(--muted)}
.slrow.tall{min-height:60px;padding-top:12px;padding-bottom:12px}
.lroom{flex:0 1 300px;min-width:0;text-align:right}
.rnote{display:flex;align-items:flex-start;gap:12px;padding:12px 20px;font:400 13px/1.5 Barlow;color:var(--muted)}
.rnote .tag{flex:none;font:600 11px/1.5 Barlow;letter-spacing:.12em;text-transform:uppercase;color:var(--ink);width:96px}
.rnote b{font-weight:600;color:var(--ink)}
.chip.add{border-style:dashed;color:var(--muted)}
.slrow{width:100%;min-height:48px;display:flex;align-items:center;gap:12px;padding:8px 20px;border:0;background:transparent;color:var(--ink);text-align:left;cursor:pointer;font:400 14px/1.3 Barlow}
.slrow:hover{background:var(--raised)}
.slrow.selected{background:var(--wash);box-shadow:inset 3px 0 0 var(--accent)}
.lnum{width:24px;height:24px;flex:none;display:flex;align-items:center;justify-content:center;font:500 12px/1 'Roboto Mono',monospace;background:var(--raised);color:var(--muted)}
.lnum.open{background:var(--c-return);color:#0E1012}
.valves{display:flex;gap:4px}
.valves > div{width:30px;height:30px;display:flex;align-items:center;justify-content:center;font:500 12px/1 'Roboto Mono',monospace;background:var(--raised);color:var(--muted)}
.valves > div.open{background:var(--c-return);color:#0E1012}
.valves > div.opening{background:repeating-linear-gradient(135deg,rgba(91,155,239,.35) 0 4px,transparent 4px 8px);box-shadow:inset 0 0 0 1px var(--c-return);color:var(--ink)}
.valves > div.closing{box-shadow:inset 0 0 0 1px var(--muted);color:var(--ink)}
.vlegend{display:flex;flex-wrap:wrap;gap:4px 14px;font:400 12px/1.3 Barlow,sans-serif;color:var(--muted)}
.vlegend i{display:inline-block;width:10px;height:10px;margin-right:6px;vertical-align:-1px}
.vlegend .o{background:var(--c-return)}
.vlegend .g{background:repeating-linear-gradient(135deg,rgba(91,155,239,.5) 0 2px,transparent 2px 4px);box-shadow:inset 0 0 0 1px var(--c-return)}
.vlegend .c{box-shadow:inset 0 0 0 1px var(--muted)}
.moves{margin-bottom:24px;padding:12px 14px;border-left:2px solid var(--c-return);background:var(--raised);font:400 13px/1.45 Barlow,sans-serif;color:var(--ink)}
.moves b{font-weight:600}
.btn.off{opacity:.45;pointer-events:none}
.pumpchk{display:flex;flex-wrap:wrap;align-items:center;gap:12px 16px}
.ctable .cname{display:flex;flex-direction:column;gap:2px}
.ctable .cname .sub{font:400 12px/1.3 Barlow,sans-serif;color:var(--muted)}
.ctable{width:100%;border-collapse:collapse;font:400 14px/1.3 Barlow}
.ctable th{font:600 11px/1 Barlow;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);text-align:left;padding:12px 20px;white-space:nowrap;border-bottom:1px solid var(--line)}
.ctable td{padding:10px 20px;vertical-align:middle;border-bottom:1px solid var(--line)}
.ctable td.part{white-space:nowrap;width:auto}
.ctable td.num .inpu{justify-content:flex-end}
.ctable td.num .inpu .inp{width:72px}
.ctable td.num .inpu .small:empty{display:none}
.ctable tr:last-child td{border-bottom:0}
.ctable td.num,.ctable th.num{text-align:right;width:120px;white-space:nowrap}
.ctable td:first-child,.ctable th:first-child{width:72px}
.ctable td.cur{background:var(--wash);color:var(--accent-ink);font-weight:600}
.ctable td.pend{color:var(--disabled)}
.tscroll{overflow-x:auto}
.dot{width:8px;height:8px;border-radius:50%;flex:none}
.col-type{flex:none;width:248px;display:flex;justify-content:flex-end}
.col-type .seg button{height:32px;font-size:13px}
@container page (max-width:760px){.col-type{width:auto;flex-basis:100%;justify-content:flex-start;padding-left:36px}.wrap{padding:20px 16px;gap:20px;grid-template-columns:minmax(0,1fr)}.rail{position:static}.content{gap:24px}.row,.row.tall,.slrow,.rnote{padding-left:16px;padding-right:16px}.slrow{flex-wrap:wrap}.lroom{flex-basis:100%;text-align:left;padding-left:36px}.rnote{flex-wrap:wrap}.rnote .tag{width:auto;flex-basis:100%}.chips{padding:16px}.notice{padding:12px 16px}.ctable th,.ctable td{padding-left:12px;padding-right:12px}.col-pill{width:auto}.col-read{width:auto}.col-act{width:auto}.col-acts{min-width:0}.row.wrapsm{flex-wrap:wrap}.row.wrapsm .stack{flex-basis:100%}.g3{grid-template-columns:minmax(0,1fr)}.step .sub{display:none}.step{min-height:44px}}
.status.open{background:var(--c-open-wash);color:var(--c-return)}
.status.warn{background:var(--wash);color:var(--pending)}
.lrow .seg button{height:30px;font-size:13px;padding:0 10px}
.tlstrip{position:relative}
.tlstrip > span{position:absolute;top:0;bottom:0;background:var(--c-return)}
.mc-pump{position:absolute;bottom:0;height:6px;background:var(--c-return);opacity:.8}
.loopnote{padding:12px 16px;border-top:1px solid var(--line);font:400 13px/1.5 Barlow;color:var(--muted)}
.drow .sub{color:var(--muted);font-size:13px}
.tlax > span{position:absolute;top:0;white-space:nowrap}
.tlrow .num{white-space:nowrap}
.form2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px 40px;width:100%}
.form2 > div{display:flex;flex-direction:column;gap:8px;min-width:0}
.form2 .small{color:var(--muted)}
.formrow{padding-top:16px;padding-bottom:16px}
.mono{font:400 12px/1.3 'Roboto Mono',monospace;color:var(--muted);text-align:right;min-width:0;overflow-wrap:anywhere}
.vrow .inp{max-width:320px}
.progress{height:4px;background:var(--raised)}
.mono.left{text-align:left}
.slider{display:flex;align-items:center;gap:12px;max-width:320px}
.slider input{flex:1;accent-color:var(--accent)}
.slider b{font:600 14px/1 Barlow,sans-serif;min-width:56px}
.vcell{display:inline-flex;align-items:center;gap:8px;min-width:0}
.vic2{width:18px;height:18px;flex:none;overflow:visible}
.badge{display:inline-flex;align-items:center;justify-content:center;min-width:26px;height:18px;padding:0 4px;border:1px solid var(--line);border-radius:2px;font:600 10px/1 'Roboto Mono',monospace;color:var(--muted);letter-spacing:.04em}
.optional{font:400 12px/1 Barlow;color:var(--muted);margin-left:6px}
.picker{padding:12px 16px;display:flex;flex-direction:column;gap:8px;background:var(--canvas);border-top:1px solid var(--line)}
.picker .inp{max-width:none}
.pk-results{max-height:240px;overflow:auto;border:1px solid var(--line)}
.pk-results button{display:flex;flex-direction:column;align-items:flex-start;gap:2px;width:100%;padding:8px 12px;border:0;border-top:1px solid var(--line);background:none;color:var(--ink);text-align:left;cursor:pointer;font:400 14px/1.3 Barlow}
.pk-results button:first-child{border-top:0}
.pk-results button:hover{background:var(--raised)}
.pk-results button.on{background:var(--wash)}
.pk-results small{font:400 11px/1.3 'Roboto Mono',monospace;color:var(--muted)}
.lshead,.lsrow{display:grid;grid-template-columns:36px minmax(0,1.4fr) 150px minmax(0,1.2fr) 150px 72px;align-items:center;gap:16px;padding:0 16px}
.lshead{min-height:36px;font:600 11px/1 Barlow;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
.lsrow{min-height:56px;padding-top:10px;padding-bottom:10px}
.lsrow.editing{background:var(--wash);box-shadow:inset 3px 0 0 var(--accent)}
.leditor{display:flex;flex-direction:column;background:var(--canvas)}
.leditor > * + *{border-top:1px solid var(--line)}
.leditfoot{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:12px 20px}
.leditfoot .spacer{flex:1}
.fsensor{display:flex;flex-direction:column;align-items:flex-end;gap:6px;min-width:0}
.wrap.guide{grid-template-columns:minmax(0,1fr);max-width:900px}
.chips .chip{height:34px}
/* Areas: the loops table, the autocomplete, who decides each area */
.lshead.ar,.lsrow.ar{grid-template-columns:36px minmax(0,1.2fr) minmax(0,1.6fr) 150px 72px}
@container page (max-width:760px){.lshead.ar{display:none}.lsrow.ar{grid-template-columns:28px minmax(0,1fr) auto}.lsrow.ar > :nth-child(2){grid-column:2;grid-row:1}.lsrow.ar > :nth-child(3),.lsrow.ar > :nth-child(4){grid-column:2 / -1}.lsrow.ar > :nth-child(5){grid-column:3;grid-row:1}}
.dlist{display:flex;flex-direction:column;gap:4px;font:400 13px/1.35 Barlow;min-width:0}
.dlist b{font-weight:600;color:var(--ink)}
.dlist span{color:var(--muted)}
.dlist .none{color:var(--pending)}
.ac{position:relative;max-width:640px}
.ac-box{display:flex;flex-wrap:wrap;align-items:center;gap:6px;min-height:44px;padding:5px 6px;border:1px solid var(--line);border-radius:2px;background:var(--canvas);box-sizing:border-box;min-width:0}
.ac.open .ac-box{outline:2px solid var(--accent);outline-offset:1px;position:relative;z-index:20}
.ac-box input{flex:1 1 120px;min-width:80px;height:32px;border:0;background:transparent;color:var(--ink);font:400 14px/1 Barlow;padding:0 6px;outline:none}
.bp .ac-box input:focus-visible{outline:none}
.ac:not(.open) .ac-box:focus-within{outline:2px solid var(--accent);outline-offset:1px}
.tok{display:inline-flex;align-items:center;gap:6px;padding:4px 4px 4px 10px;border:1px solid var(--line);border-radius:2px;background:var(--raised);max-width:100%;min-width:0;box-sizing:border-box}
.tok .tt{display:flex;flex-direction:column;gap:2px;min-width:0}
.tok .tn{font:600 13px/1.2 Barlow;color:var(--ink)}
.tok .tw{font:400 11px/1.2 Barlow;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tok .tx{width:28px;height:28px;border:0;background:none;color:var(--muted);font:400 16px/1 Barlow;cursor:pointer;flex:none}
.tok .tx:hover{color:var(--ink)}
.tok .tx:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
.tok.sug{border-style:dashed;background:var(--wash)}
.sugtag{font:600 10px/1 Barlow;letter-spacing:.1em;text-transform:uppercase;color:var(--accent-ink);margin-left:2px}
.ac-menu{position:absolute;top:calc(100% + 4px);left:0;right:0;z-index:20;background:var(--raised);border:1px solid var(--line);border-radius:2px;padding:4px 0;box-shadow:0 8px 24px rgba(0,0,0,.35);max-height:280px;overflow:auto}
.bp.light .ac-menu{box-shadow:0 8px 24px rgba(0,0,0,.12)}
.ac-opt{display:flex;align-items:center;justify-content:space-between;gap:12px;width:100%;min-height:40px;padding:6px 14px;border:0;background:none;color:var(--ink);font:400 14px/1.3 Barlow;text-align:left;cursor:pointer}
.ac-opt:hover,.ac-opt.hi{background:var(--surface)}
.ac-opt .meta{font:400 12px/1.3 Barlow;color:var(--muted);text-align:right}
.ac-opt b{font-weight:700;color:var(--accent-ink)}
.ac-foot{padding:8px 14px;border-top:1px solid var(--line);font:400 12px/1.4 Barlow;color:var(--muted)}
.ac-none{padding:8px 14px;font:400 13px/1.4 Barlow;color:var(--muted)}
.fieldblock{display:flex;flex-direction:column;gap:8px;padding:16px 20px}
.fieldblock .fl{font:600 12px/1 Barlow;color:var(--muted)}
.fieldblock .hint{font:400 12px/1.5 Barlow;color:var(--muted)}
.erow{display:grid;grid-template-columns:150px minmax(0,1fr);gap:8px 16px;align-items:start;padding:14px 20px}
.el{font:600 13px/1.3 Barlow;padding-top:10px}
.ebody{display:flex;flex-direction:column;align-items:flex-start;gap:8px;min-width:0}
.ebody > .small{color:var(--muted)}
.ewide{width:100%;max-width:480px}
.ewide .inp{width:100%;max-width:none}
.pkbox{width:100%;min-height:40px;padding:6px 34px 6px 10px;display:flex;align-items:center;border:1px solid var(--line);border-radius:2px;background:var(--canvas);color:var(--ink);text-align:left;cursor:pointer;position:relative;font:400 14px/1.3 Barlow}
.pkbox::after{content:'▾';position:absolute;right:12px;top:50%;transform:translateY(-50%);color:var(--muted)}
.pkbox:hover{border-color:var(--muted)}
.pkbox.open,.pkbox:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.pkbox.warn{border-color:var(--pending)}
.pkbox.empty .pkb-name{color:var(--muted)}
.pkb-main{display:flex;flex-direction:column;gap:2px;min-width:0}
.pkb-name{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pkb-id{font:400 11px/1.3 'Roboto Mono',monospace;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.arules{display:flex;flex-direction:column}
.arhead{padding:16px 20px 4px;display:flex;flex-direction:column;gap:2px;font-weight:600}
.arhead .small{font-weight:400}
.argrid{display:grid;grid-template-columns:150px 210px minmax(0,1fr) 170px;gap:8px 16px;align-items:start;padding:12px 20px;border-top:1px solid var(--line)}
.argrid.ahead{border-top:0;padding-top:10px;padding-bottom:6px;font:600 11px/1 Barlow;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
.arname{font:600 14px/1.3 Barlow;padding-top:10px;display:flex;flex-direction:column;gap:2px}
.arname small{font:400 12px/1.3 Barlow;color:var(--muted)}
.argrid.fallback .arname{font-weight:500}
.arcell{display:flex;flex-direction:column;align-items:stretch;gap:6px;min-width:0}
.arcell > .small{padding-top:10px}
.arcell .dd,.arcell .dd-btn{width:100%}
.artarget{align-items:flex-start}
.ark{display:none}
.arwarn{color:var(--pending) !important;padding-top:0 !important}
.arnotes{grid-column:2 / -1;display:flex;flex-direction:column;gap:4px}
.arfold{display:flex;align-items:center;gap:16px;padding:12px 20px;border-top:1px solid var(--line)}
.arfold .grow{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}
.arname .arhide{align-self:flex-start;margin-top:6px;padding:0;height:auto;color:var(--muted)}
.arnotes .small{color:var(--muted)}
@container page (max-width:760px){.erow{grid-template-columns:minmax(0,1fr);padding:12px 16px}.el{padding-top:0}.argrid.ahead{display:none}.argrid{grid-template-columns:minmax(0,1fr);padding:14px 16px}.arname{padding-top:0}.ark{display:block;font:600 10px/1 Barlow;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}.ark:empty{display:none}.arcell > .small{padding-top:0}.arnotes{grid-column:1}.arhead{padding:14px 16px 4px}}
.rs-panel{width:100%}
.rs-panel .picker{border:1px solid var(--line)}
.pk-note{font-family:Barlow,sans-serif;color:var(--pending)}
.seg.sm button{height:30px;padding:0 10px;font-size:12px}
.dd-btn.mono{font-family:'Roboto Mono',monospace;font-size:13px}
.exrow{display:grid;grid-template-columns:200px minmax(0,1fr) auto;gap:16px;align-items:center;padding:12px 16px}
.exrow .ac{max-width:none}
.exrow.warnrow{box-shadow:inset 3px 0 0 var(--pending)}
.sugbar{box-shadow:inset 3px 0 0 var(--accent)}
.lnk{background:none;border:0;padding:0;color:var(--accent-ink);font:600 13px/1.4 Barlow;cursor:pointer;text-decoration:underline}
.lnk.quiet{color:var(--muted);font:400 12px/1.5 Barlow;text-decoration:underline}
.btn.dangerq{background:transparent;border-color:var(--line);color:var(--danger)}
@container page (max-width:760px){.fieldblock{padding-left:16px;padding-right:16px}.exrow{grid-template-columns:minmax(0,1fr) auto;row-gap:8px}.exrow .ac{grid-column:1 / -1;grid-row:2}.ac-menu{max-height:240px}}
@container page (max-width:760px){.lshead{display:none}.lsrow{grid-template-columns:28px minmax(0,1fr) auto;row-gap:4px}.lsrow > :nth-child(3),.lsrow > :nth-child(4),.lsrow > :nth-child(5){grid-column:2 / -1}.lsrow > :nth-child(6){grid-column:3;grid-row:1}.leditfoot,.picker{padding-left:16px;padding-right:16px}.fsensor{align-items:flex-start}}
.progress > div{height:100%;background:var(--accent)}
.wrap .footer .spacer{flex:1}
.form2 .seg{align-self:flex-start}
.floorrow{display:grid;grid-template-columns:minmax(0,1fr) 180px minmax(0,320px);align-items:center;gap:16px;padding:12px 20px}
.floorrow .sub{font:400 12px/1.4 Barlow;color:var(--muted)}
.bp input[type=number]{-moz-appearance:textfield}
.bp input[type=number]::-webkit-inner-spin-button,.bp input[type=number]::-webkit-outer-spin-button{-webkit-appearance:none;margin:0}
@container page (max-width:760px){.form2{grid-template-columns:minmax(0,1fr)}.mono{text-align:left}.floorrow{grid-template-columns:minmax(0,1fr);padding:12px 16px}}
@container page (max-width:760px){.tlax span.alt{display:none}}
.tbl td b{font-weight:600}
.lname .tag{display:inline-block;margin-left:8px;padding:2px 6px;border-radius:2px;background:var(--wash);color:var(--accent-ink);font:600 10px/1.3 Barlow;letter-spacing:.1em;text-transform:uppercase}
@container page (max-width:760px){.lrow .num,.lrow .rt{display:none}.lmeta{display:block;margin-top:4px}.lrow{grid-template-columns:28px minmax(0,1fr) auto}.lrow .act{grid-column:2 / -1}}
/* 0.4.4: the Chart kit's toolbars, and the loop lanes with their names */
/* the kit's readout tail is .bc-v.wrap; the settings layout's .wrap must not reach it */
.bc-read .bc-v.wrap{display:inline;max-width:none;margin:0;padding:0;gap:0;grid-template-columns:none}
.dd{flex:none;max-width:100%}
.dd-btn{max-width:100%;overflow:hidden;text-overflow:ellipsis}
.legend .lgk{display:inline-flex;align-items:center;gap:6px;align-self:center}
.band > .chart + .legend{border-top:0}
.small.note{padding:0 20px 14px}
.ck.tlk{--pl:150px}
.ck.tlk .ck-pt{margin-left:0}
.ck.tlk .ck-lanes{margin-top:0}
.ck.tlk .ck-lane .ln{padding-right:10px;text-overflow:ellipsis}
.ck.tlk .ck-lane .ls{display:none}
@container page (max-width:760px){
 .dd-opt{white-space:normal;height:auto;min-height:36px;padding-top:9px;padding-bottom:9px;line-height:1.3}
 .ck.tlk{--pl:34px}
 .ck.tlk .ck-lane .lf{display:none}
 .ck.tlk .ck-lane .ls{display:inline}
}
`;

/** The phone header's icons: stroke glyphs that take the text colour (the same as NSPanel Companion's). */
const SHOWN = 4; // Steps today: rows shown until Show all
const BAR_ICONS = {
  menu: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>',
  back: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>',
  setup: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/></svg>',
};

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// ---- Settings kit, shared by the Boiler and Underfloor heating pages -------------------------
const LOST = "Lost the connection to Home Assistant, reconnecting…";
// Home Assistant rejects in several shapes: {code, message}, {error: {code, message}}, a number.
const errText = (err) => {
  if (err == null) return "Something went wrong.";
  if (typeof err === "string") return err;
  const msg = err.message || err.error?.message || "";
  if (err === 3 || err.code === 3 || err.error?.code === 3 || /connection lost/i.test(msg)) return LOST;
  return msg || (typeof err.code === "string" ? err.code : "") || "Home Assistant refused the request.";
};
const errCode = (err) => (typeof err?.code === "string" ? err.code : typeof err?.error?.code === "string" ? err.error.code : "");
// Unsaved changes = leaves of the draft that differ from what is saved; changing one back makes it 0.
const countDiff = (a, b) => {
  if (a === b) return 0;
  const oa = a !== null && typeof a === "object", ob = b !== null && typeof b === "object";
  if (!oa || !ob) return (a ?? null) === (b ?? null) || (a != null && b != null && Number(a) === Number(b) && !isNaN(Number(a))) ? 0 : 1;
  if (Array.isArray(a) || Array.isArray(b)) return JSON.stringify(a) === JSON.stringify(b) ? 0 : 1;
  let n = 0;
  for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) n += countDiff(a[k], b[k]);
  return n;
};
const TABS = { now: "Now", history: "History", settings: "Settings" };
const tabFromHash = () => TABS[(location.hash || "").slice(1).toLowerCase()] || null;
// − / + around a number input. step, min and max are in the units shown.
const stepperHtml = (inputHtml, { min = null, max = null, value = null, err = "" } = {}) => {
  const v = value === "" || value == null ? null : Number(value);
  return `<span class="stp${err ? " err" : ""}"><button type="button" class="sb" data-sb="-1" aria-label="Less"${v != null && min != null && v <= min ? " disabled" : ""}>−</button>${inputHtml}<button type="button" class="sb" data-sb="1" aria-label="More"${v != null && max != null && v >= max ? " disabled" : ""}>+</button></span>`;
};
const ferrHtml = (err) => (err ? `<span class="ferr" role="alert">${esc(err)}</span>` : "");
const f1 = (v) => (v == null ? "—" : Number(v).toFixed(1));
const hhmm = (t) => {
  const d = new Date(t * 1000);
  return String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
};
const ago = (t) => {
  if (t == null) return "never";
  const s = Math.max(0, Math.round(Date.now() / 1000 - t));
  return s < 90 ? s + " s ago" : Math.round(s / 60) + " min ago";
};
const SEV = { critical: ["status sev critical", "Critical"], warning: ["status sev waiting", "Warning"], info: ["status sev offline", "Info"] };
// Calendar days as local ISO strings ("2026-11-28"); noon avoids DST edges.
const isoOf = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const dOf = (iso) => new Date(iso + "T12:00");
const addDays = (iso, n) => { const d = dOf(iso); d.setDate(d.getDate() + n); return isoOf(d); };
const addMonths = (iso, n) => { const d = dOf(iso); d.setDate(1); d.setMonth(d.getMonth() + n); return isoOf(d); };
const monthEnd = (iso) => { const d = dOf(iso); d.setMonth(d.getMonth() + 1, 0); return isoOf(d); };
const daysIn = (a, b) => Math.round((dOf(b) - dOf(a)) / 86400000) + 1;
const MON = (iso) => dOf(iso).toLocaleDateString([], { month: "short" });
const dayMon = (iso) => `${dOf(iso).getDate()} ${MON(iso)}`;
const monthName = (iso, withYear) => dOf(iso).toLocaleDateString([], withYear ? { month: "long", year: "numeric" } : { month: "long" });
const fmtRange = (a, b) => {
  if (a === b) return dayMon(a);
  const thisYear = String(new Date().getFullYear());
  if (a.endsWith("-01") && b === monthEnd(a)) return monthName(a, !a.startsWith(thisYear));
  if (a.slice(0, 7) === b.slice(0, 7)) return `${dOf(a).getDate()} – ${dayMon(b)}`;
  return `${dayMon(a)} – ${dayMon(b)}`;
};
const minIso = (a, b) => (a < b ? a : b);
const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "Thu 12 Nov" */
const dayLabel = (d) => `${DAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]}`;
/** "Thu 27 Nov 2025": with the year when it is not this one, for the moment compared with. */
const dayLabelY = (d) => `${dayLabel(d)}${d.getFullYear() !== new Date().getFullYear() ? ` ${d.getFullYear()}` : ""}`;
/** Epoch seconds of a wall-clock moment in a time zone (Home Assistant's), not the browser's. */
const zoneFull = {};
const zonedEpoch = (y, mo, d, h, tz) => {
  const want = Date.UTC(y, mo - 1, d, h);
  try {
    const f = (zoneFull[tz || ""] ||= new Intl.DateTimeFormat("en-US", { timeZone: tz || undefined, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" }));
    let t = want;
    // The zone's offset at that moment, found by asking what its clock says; twice covers a DST edge.
    for (let i = 0; i < 3; i++) {
      const p = Object.fromEntries(f.formatToParts(new Date(t)).map((x) => [x.type, x.value]));
      const wall = Date.UTC(Number(p.year), Number(p.month) - 1, Number(p.day), Number(p.hour) % 24, Number(p.minute), Number(p.second));
      if (!Number.isFinite(wall)) throw new Error("unreadable");
      if (wall === want) break;
      t += want - wall;
    }
    return t / 1000;
  } catch (_e) {
    return new Date(y, mo - 1, d, h).getTime() / 1000;
  }
};
/** Today (or another moment) as YYYY-MM-DD in a time zone. */
const isoDayIn = (d, tz) => {
  try { return new Intl.DateTimeFormat("en-CA", { timeZone: tz || undefined, year: "numeric", month: "2-digit", day: "2-digit" }).format(d); } catch (_e) { return isoOf(d); }
};
/** A YYYY-MM-DD day at an hour in a time zone, in seconds. */
const dayAt = (iso, hour, tz) => { const [y, m, d] = String(iso).split("-").map(Number); return zonedEpoch(y, m, d, hour, tz); };
const maxIso = (a, b) => (a > b ? a : b);

// Make `target`'s children look like `source`'s, touching only what differs.
// Nodes are matched by position; a focused input keeps what is being typed.
function morphChildren(target, source) {
  const a = Array.from(target.childNodes);
  const b = Array.from(source.childNodes);
  for (let i = 0; i < b.length; i++) {
    if (!a[i]) { target.appendChild(b[i].cloneNode(true)); continue; }
    morphNode(a[i], b[i]);
  }
  for (let i = a.length - 1; i >= b.length; i--) target.removeChild(a[i]);
}

function morphNode(old, fresh) {
  if (old.nodeType !== fresh.nodeType || old.nodeName !== fresh.nodeName) {
    old.replaceWith(fresh.cloneNode(true));
    return;
  }
  if (old.nodeType === Node.TEXT_NODE || old.nodeType === Node.COMMENT_NODE) {
    if (old.nodeValue !== fresh.nodeValue) old.nodeValue = fresh.nodeValue;
    return;
  }
  if (old.nodeType !== Node.ELEMENT_NODE) return;
  const focused = old === old.getRootNode().activeElement && (old.tagName === "INPUT" || old.tagName === "SELECT");
  for (const { name } of Array.from(old.attributes)) if (!fresh.hasAttribute(name)) old.removeAttribute(name);
  for (const { name, value } of Array.from(fresh.attributes)) {
    if (focused && name === "value") continue;
    if (old.getAttribute(name) !== value) old.setAttribute(name, value);
  }
  if (old.tagName === "INPUT" && !focused) {
    if (old.type === "checkbox") old.checked = fresh.hasAttribute("checked");
    else if (fresh.hasAttribute("value") && old.value !== fresh.getAttribute("value")) old.value = fresh.getAttribute("value");
  }
  if (old.tagName === "STYLE") {
    if (old.textContent !== fresh.textContent) old.textContent = fresh.textContent;
    return;
  }
  morphChildren(old, fresh);
}

const STATUS_PILL = { Heating: "status open", Idle: "status offline", Summer: "status offline", Guard: "status critical" };
const VALVE_PILL = {
  open: ["Open", "status open"], opening: ["Opening", "status open"], closed: ["Closed", "status offline"],
  closing: ["Closing", "status offline"], unknown: ["Unknown", "status warn"],
};
// Valve now: a water drop, blue while water flows, crossed out when it doesn't, orange when unknown.
const DROP = "M9 1.5C6 6 3.5 9 3.5 11.5a5.5 5.5 0 0 0 11 0C14.5 9 12 6 9 1.5Z";
const dropIcon = (state) => {
  const style = {
    open: "fill:var(--c-return)", opening: "fill:var(--c-open-wash);stroke:var(--c-return);stroke-width:1.4",
    closed: "fill:none;stroke:var(--muted);stroke-width:1.4", closing: "fill:var(--raised);stroke:var(--muted);stroke-width:1.4",
  }[state];
  if (!style) return `<svg class="vic2" viewBox="0 0 18 18" aria-hidden="true"><circle cx="9" cy="9" r="7" fill="none" stroke="var(--pending)" stroke-width="1.5"></circle><text x="9" y="12.5" text-anchor="middle" font-size="10" font-weight="700" fill="var(--pending)">?</text></svg>`;
  const slash = state === "closed" || state === "closing" ? '<path d="M2 16 16 2" stroke="var(--muted)" stroke-width="1.6"></path>' : "";
  return `<svg class="vic2" viewBox="0 0 18 18" aria-hidden="true"><path d="${DROP}" style="${style}"></path>${slash}</svg>`;
};
const fullName = (loop) => (/^loop\s*\d+$/i.test(loop.name.trim()) ? `Loop ${loop.n}` : `Loop ${loop.n} · ${loop.name}`);
const dur = (s) => (s >= 60 && s % 60 ? `${Math.floor(s / 60)} min ${Math.round(s % 60)} s` : `${Math.round(s / 60)} min`);

const CAL_ORDER = [1, 2, 3, 0]; // pump speed per calibration reading; 0 = pump off

// =================================================================================================
// Chart kit — one chart that behaves as the Boiler History chart does: ‹ − + › to move and zoom,
// drag (and pinch) to move, Ctrl/⌘ + wheel to zoom, double-click to show everything, tap a column
// to read every visible series (with "was" values when comparing), a crosshair, and legend chips
// that switch series on and off. Self-contained, so it can be copied whole into the Boiler and
// Underfloor heating pages: add CK_STYLES to the page's styles, make one `new ChartKit({ render })`,
// send it the stack's pointer, wheel and dblclick events and every click whose data-act starts
// with "ck-". A chart is drawn with `kit.html(key, config)`; what it shows (zoom, the moment being
// read, hidden series) is kept per key in the kit, so a live update redraws without losing it.
// =================================================================================================
const CK_STYLES = `
.ck{--pl:34px;--pr:0px;position:relative}
.ck.dual{--pr:40px}
.ck-top{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px;margin-bottom:10px}
.ck-top > .small{flex:1 1 260px;min-width:0}
.ck-ctl{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
.seg.zoom button{min-width:36px;font-size:16px;padding:0 10px}
.seg.zoom button:disabled{color:var(--disabled);cursor:default}
.bc-read{display:flex;flex-wrap:wrap;align-items:center;gap:6px 14px;min-height:40px;padding:8px 12px;background:var(--canvas);border:1px solid var(--line);margin-bottom:14px;font:400 13px/1.3 Barlow}
.bc-t{font:500 13px/1 'Roboto Mono',monospace;color:var(--ink)}
.bc-v{display:inline-flex;align-items:center;gap:6px;color:var(--muted);white-space:nowrap}
.bc-v b{color:var(--ink);font-weight:600;font-variant-numeric:tabular-nums}
.bc-v .was{font-size:12px}
.bc-v.wrap{white-space:normal;display:inline}
.ck-stack{position:relative;touch-action:pan-y;cursor:grab;-webkit-user-select:none;user-select:none}
.ck-stack.dragging{cursor:grabbing}
.ck-pt{font:600 12px/1.3 Barlow;color:var(--muted);margin:14px 0 6px var(--pl)}
.ck-pt:first-child{margin-top:0}
.ck-pt .small{font-weight:400}
.ck-p{position:relative;margin:0 var(--pr) 0 var(--pl)}
.ck-p svg{position:absolute;inset:0;width:100%;height:100%;overflow:hidden}
.ck-y{position:absolute;left:calc(-1 * var(--pl));width:calc(var(--pl) - 6px);text-align:right;font:400 11px/1 Barlow;color:var(--muted);transform:translateY(-50%);white-space:nowrap}
.ck-y.r{left:auto;right:calc(-1 * var(--pr));width:calc(var(--pr) - 6px);text-align:left}
.ck-rl{position:absolute;left:calc(100% + 6px);transform:translateY(-50%);font:600 12px/1 Barlow;white-space:nowrap}
.ck-empty{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;text-align:center;font:400 13px/1.45 Barlow;color:var(--muted)}
.ck-lanes{display:flex;flex-direction:column;gap:6px;margin:12px var(--pr) 0 0}
.ck-lane{display:grid;grid-template-columns:var(--pl) minmax(0,1fr);align-items:center}
.ck-lane .ln{font:600 10px/1 Barlow;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);overflow:hidden;white-space:nowrap}
.ck-lane svg{display:block;width:100%;height:12px;background:var(--raised)}
.cx{position:absolute;top:0;bottom:0;width:0;border-left:1px dashed var(--ink);opacity:.6;pointer-events:none;z-index:2}
.csnap{position:absolute;top:0;bottom:0;left:var(--pl);right:var(--pr);display:flex;z-index:3}
.csnap button{flex:1;min-width:0;border:0;background:transparent;padding:0;cursor:crosshair}
.csnap button:hover{background:rgba(127,127,127,.08)}
.csnap button:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
.ck-xax{position:relative;height:14px;margin:8px var(--pr) 0 var(--pl);font:400 11px/1 Barlow;color:var(--muted)}
.ck-xax span{position:absolute;top:0;white-space:nowrap}
.lg{display:inline-flex;align-items:center;gap:6px;background:none;border:1px solid var(--line);border-radius:2px;padding:4px 8px;color:var(--muted);font:400 12px/1 Barlow;cursor:pointer}
.lg.off{opacity:.55;text-decoration:line-through}
.lg:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.lg-hint{align-self:center}
.charthint{color:var(--muted);font:400 12px/1.4 Barlow;margin-left:auto;align-self:center}
.sw.dash{background:none;border-top:2px dashed var(--c-set);height:0}
.sw.odash{background:none;border-top:2px dashed var(--c-out);height:0}
.sw.fdash{background:none;border-top:2px dashed var(--c-floor);height:0}
@container page (max-width:760px){
 .charthint{margin-left:0;flex-basis:100%}
 .ck-xax span.alt{display:none}
 .ck.slim{--pr:0px}
 .ck.slim .ck-rl{display:none}
}
`;

class ChartKit {
  /** host: { render() } — the page redraws itself; the kit only keeps what each chart shows. */
  constructor(host) {
    this.host = host;
    this.st = {};
    this.cfg = {};
    this.g = null;
    this.moved = false;
    this.dragEnd = 0;
  }

  static esc(v) {
    return String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  /** What one chart shows: span and offset from the end (seconds), the moment read, hidden series. */
  state(key) {
    return (this.st[key] ||= { span: null, off: 0, at: null, hidden: new Set() });
  }

  /** A new range: show all of it and read the default moment again. Hidden series stay hidden. */
  reset(key) {
    const s = this.state(key);
    Object.assign(s, { span: null, off: 0, at: null });
  }

  _clamp(key) {
    const s = this.state(key), c = this.cfg[key];
    if (!c) return s;
    const full = Math.max(1, c.end - c.start);
    const min = Math.min(c.min || full, full);
    let span = s.span == null ? full : Math.min(Math.max(s.span, min), full);
    if (c.unit) span = Math.min(full, Math.max(c.unit, Math.round(span / c.unit) * c.unit));
    s.span = span >= full ? null : span;
    let off = Math.min(Math.max(s.off, 0), full - span);
    if (c.unit) off = Math.round(off / c.unit) * c.unit;
    s.off = Math.min(Math.max(off, 0), full - span);
    return s;
  }

  /** The window being shown: t0…t1 and x(t) across a 1000-wide plot. */
  win(key) {
    const c = this.cfg[key];
    const s = this._clamp(key);
    const full = Math.max(1, c.end - c.start);
    const span = s.span == null ? full : s.span;
    const t1 = c.end - s.off, t0 = t1 - span;
    return { t0, t1, span, full, off: s.off, hidden: s.hidden,
      x: (t) => ((t - t0) / span) * 1000, f: (t) => (t - t0) / span,
      atStart: s.off >= full - span - 0.5, atEnd: s.off <= 0.5 };
  }

  // ---- clicks: ck-nav (key:how), ck-pick (key:t), ck-series (key:id), ck-reset (key) ----------

  click(act, v) {
    const i = v.indexOf(":");
    const key = i < 0 ? v : v.slice(0, i), arg = i < 0 ? "" : v.slice(i + 1);
    if (!this.cfg[key]) return;
    const s = this.state(key);
    if (act === "ck-pick") {
      // A drag ends on a column; that is not a tap.
      if (Date.now() - this.dragEnd < 400) return;
      s.at = Number(arg);
    } else if (act === "ck-series") {
      s.hidden.has(arg) ? s.hidden.delete(arg) : s.hidden.add(arg);
    } else if (act === "ck-reset") {
      this.reset(key);
    } else if (act === "ck-nav") {
      const w = this.win(key);
      if (arg === "back") s.off = w.off + w.span / 2;
      else if (arg === "fwd") s.off = w.off - w.span / 2;
      else {
        const span = arg === "in" ? w.span / 2 : w.span * 2;
        // Zoom about the moment being read; with none, the right edge stays put.
        const mid = s.at != null && s.at >= w.t0 && s.at <= w.t1 ? s.at : null;
        s.span = span;
        s.off = mid == null ? w.off : this.cfg[key].end - (mid + span / 2);
      }
    }
    this._clamp(key);
    this.host.render();
  }

  // ---- gestures --------------------------------------------------------------------------------

  down(e) {
    const stack = e.target.closest?.("[data-ck]");
    if (!stack || !this.cfg[stack.dataset.ck]) return;
    const key = stack.dataset.ck;
    // A first finger starts a new gesture. A finger whose lift never reached the page (the element
    // under it redrawn mid-drag) must not linger and turn this tap into a pinch.
    if (!this.g || this.g.key !== key || e.isPrimary) this.g = { key, pointers: new Map() };
    const g = this.g;
    g.stack = stack;
    g.pointers.set(e.pointerId, { x: e.clientX, x0: e.clientX });
    for (const p of g.pointers.values()) p.x0 = p.x;
    const w = this.win(key);
    g.start = { span: w.span, off: w.off, width: stack.getBoundingClientRect().width || 1 };
    if (g.pointers.size === 2) { const [p, q] = [...g.pointers.values()]; g.pinch0 = Math.abs(p.x - q.x) || 1; }
    this.moved = false;
  }

  move(e) {
    const g = this.g;
    if (!g || !g.pointers.has(e.pointerId)) return;
    g.pointers.get(e.pointerId).x = e.clientX;
    const s = this.state(g.key);
    if (g.pointers.size === 1) {
      const dx = e.clientX - g.pointers.get(e.pointerId).x0;
      if (Math.abs(dx) < 6 && !this.moved) return;
      // Hold the finger only once it drags: held from the start, a plain click lands on the
      // chart instead of the moment under it, and the read-out never moves.
      if (!g.drag) { try { g.stack.setPointerCapture(e.pointerId); } catch (_) { /* not every browser allows it */ } }
      this.moved = true;
      g.drag = true;
      s.span = g.start.span;
      s.off = g.start.off + (dx / g.start.width) * g.start.span; // drag right = back in time
    } else if (g.pointers.size === 2 && g.pinch0) {
      const [p, q] = [...g.pointers.values()];
      this.moved = true;
      g.drag = true;
      s.span = g.start.span * (g.pinch0 / (Math.abs(p.x - q.x) || 1));
    }
    this._clamp(g.key);
    this._frame ||= requestAnimationFrame(() => { this._frame = null; this.host.render(); });
  }

  up(e) {
    const g = this.g;
    if (!g) return;
    g.pointers.delete(e.pointerId);
    if (!g.pointers.size) {
      const was = g.drag;
      this.g = null;
      if (was) { this.dragEnd = Date.now(); this.moved = false; this.host.render(); }
    }
  }

  wheel(e) {
    const stack = e.target.closest?.("[data-ck]");
    if (!stack || !this.cfg[stack.dataset.ck] || !(e.ctrlKey || e.metaKey)) return; // plain scrolling scrolls the page
    e.preventDefault();
    const w = this.win(stack.dataset.ck);
    this.state(stack.dataset.ck).span = w.span * (e.deltaY > 0 ? 1.25 : 1 / 1.25);
    this._clamp(stack.dataset.ck);
    this.host.render();
  }

  dbl(e) {
    const stack = e.target.closest?.("[data-ck]");
    if (!stack || !this.cfg[stack.dataset.ck]) return;
    this.reset(stack.dataset.ck);
    this.host.render();
  }

  // ---- helpers for the charts' own drawing -----------------------------------------------------

  /** Evenly spaced values over start…end as [t, v] at each bucket's middle. */
  static buckets(values, start, end) {
    const n = (values || []).length;
    const step = (end - start) / Math.max(1, n);
    return (values || []).map((v, i) => [start + (i + 0.5) * step, typeof v === "number" && Number.isFinite(v) ? v : null]);
  }

  /** The point nearest t, within `within` seconds; null when there is none or it has no value. */
  static at(points, t, within = Infinity) {
    if (!points || !points.length) return null;
    let lo = 0, hi = points.length - 1;
    while (lo < hi) { const mid = (lo + hi) >> 1; if (points[mid][0] < t) lo = mid + 1; else hi = mid; }
    const cand = [points[lo], points[lo - 1]].filter(Boolean).sort((a, b) => Math.abs(a[0] - t) - Math.abs(b[0] - t))[0];
    return cand && Math.abs(cand[0] - t) <= within ? cand : null;
  }

  /** Path data for the points inside the window (one either side), broken where nothing was recorded. */
  static path(points, w, y) {
    const out = [];
    let open = false;
    const n = (points || []).length;
    for (let i = 0; i < n; i++) {
      const [t, v] = points[i];
      const next = points[i + 1], prev = points[i - 1];
      if (t < w.t0 && !(next && next[0] >= w.t0)) continue;
      if (t > w.t1 && !(prev && prev[0] <= w.t1)) continue;
      if (v === null || v === undefined) { open = false; continue; }
      out.push(`${open ? "L" : "M"}${w.x(t).toFixed(1)} ${y(v).toFixed(1)}`);
      open = true;
    }
    return out.join(" ");
  }

  /** Values of the points inside the window. */
  static seen(points, w) {
    return (points || []).filter(([t, v]) => t >= w.t0 && t <= w.t1 && typeof v === "number").map(([, v]) => v);
  }

  /** Spans [a, b] as rects across the plot. */
  static spans(spans, w, height, fill) {
    return (spans || []).filter(([a, b]) => b > w.t0 && a < w.t1).map(([a, b]) => {
      const x0 = Math.max(0, w.x(a)), x1 = Math.min(1000, w.x(b));
      return `<rect x="${x0.toFixed(1)}" y="0" width="${Math.max(1, x1 - x0).toFixed(1)}" height="${height}" fill="${fill}"></rect>`;
    }).join("");
  }

  /** A tick ladder: lo…hi in `step`s, with y(v) for a plot `height` high. */
  static scale(lo, hi, height, step) {
    const y = (v) => height - ((v - lo) / Math.max(1e-9, hi - lo)) * height;
    const ticks = [];
    for (let v = hi; v >= lo - 1e-9; v -= step) ticks.push({ v: Math.round(v * 100) / 100, y: y(v), top: `${((y(v) / height) * 100).toFixed(2)}%` });
    return { lo, hi, y, ticks };
  }

  static grid(ticks, extra = "") {
    return ticks.map((t) => `<line x1="0" x2="1000" y1="${t.y.toFixed(1)}" y2="${t.y.toFixed(1)}" stroke="var(--line)" stroke-width="1" vector-effect="non-scaling-stroke"${extra}></line>`).join("");
  }

  static ylabs(ticks, fmt, right = false) {
    return ticks.map((t) => `<div class="ck-y${right ? " r" : ""}" style="top:${t.top}">${ChartKit.esc(fmt(t.v))}</div>`).join("");
  }

  static two(n) { return String(n).padStart(2, "0"); }

  /** Clock-aligned time labels for the window, as the Underfloor heating page's _clockAxis. */
  static axis(w, { now = null } = {}) {
    const D = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"], M = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    const hours = w.span / 3600;
    const marks = [];
    const d = new Date(w.t0 * 1000);
    const hm = (x) => `${ChartKit.two(x.getHours())}:${ChartKit.two(x.getMinutes())}`;
    if (hours <= 80) {
      const every = hours <= 3 ? 0.5 : hours <= 8 ? 1 : hours <= 30 ? 3 : 12;
      d.setMinutes(0, 0, 0);
      for (let t = d.getTime() / 1000; t <= w.t1; t += 1800) {
        const x = new Date(t * 1000), h = x.getHours() + x.getMinutes() / 60;
        if (t < w.t0 || Math.abs(h / every - Math.round(h / every)) > 1e-6) continue;
        marks.push([t, every >= 12 ? `${D[x.getDay()]} ${hm(x)}` : hm(x)]);
      }
    } else {
      const days = w.span / 86400;
      const every = days <= 10 ? 1 : days <= 20 ? 2 : days <= 45 ? 5 : days <= 100 ? 14 : 30;
      d.setHours(12, 0, 0, 0);
      const marksAll = [];
      for (; d.getTime() / 1000 <= w.t1; d.setDate(d.getDate() + 1)) if (d.getTime() / 1000 >= w.t0) marksAll.push(new Date(d));
      // Counted back from the latest day, so the newest day is always labelled.
      marksAll.reverse().forEach((x, k) => { if (k % every === 0) marks.push([x.getTime() / 1000, days <= 10 ? `${D[x.getDay()]} ${x.getDate()}` : `${x.getDate()} ${M[x.getMonth()]}`]); });
      marks.reverse();
    }
    const out = [];
    let k = 0;
    if (now != null && now >= w.t0 && now <= w.t1) out.push(`<span style="left:${(w.f(now) * 100).toFixed(2)}%;transform:${w.f(now) < 0.02 ? "none" : "translateX(-50%)"}">now</span>`);
    for (const [t, label] of marks) {
      const p = w.f(t) * 100;
      if (now != null && Math.abs(p - w.f(now) * 100) < 9) continue;
      const tr = p < 2 ? "none" : p > 98 ? "translateX(-100%)" : "translateX(-50%)";
      out.push(`<span${k++ % 2 ? ' class="alt"' : ""} style="left:${p.toFixed(2)}%;transform:${tr}">${ChartKit.esc(label)}</span>`);
    }
    return out.join("");
  }

  // ---- the chart -------------------------------------------------------------------------------

  /**
   * config:
   *   start, end      the whole range (seconds); min: the shortest window; unit: snap the window to whole units
   *   summary(w)      the line above the chart
   *   controls        extra html beside ‹ − + › (range presets, dates)
   *   readout(t, w)   → { t, time, vals: [{k, v, was, swc, sw}], tail } for the moment t
   *   defaultAt       "end" (latest, the default) or "start" (now, for a forecast); latest: the word after it
   *   panels(w)       the plots, lanes and labels inside the stack (w.at is the moment read)
   *   snaps(w)        the moments the tap columns read (default 48 even columns)
   *   axis(w)         the time labels (default ChartKit.axis)
   *   legend          [{id, label, swc, sw}] chips; extras: html after them; hint: the words at the end
   *   cls             "dual" for a right-hand axis, "slim" to drop the right gutter on a phone
   */
  html(key, c) {
    this.cfg[key] = { start: c.start, end: c.end, min: c.min, unit: c.unit };
    const s = this.state(key);
    const w = this.win(key);
    const E = ChartKit.esc;
    const atRaw = s.at != null && s.at >= w.t0 && s.at <= w.t1 ? s.at : null;
    const fallback = c.defaultAt === "start" ? w.t0 : w.t1;
    const rd = c.readout(atRaw ?? fallback, w) || { t: atRaw ?? fallback, time: "", vals: [] };
    const edge = c.defaultAt === "start" ? w.atStart : w.atEnd;
    w.at = rd.t;
    const nav = `<div class="seg zoom" role="group" aria-label="Move and zoom the chart">
      <button type="button" data-act="ck-nav" data-v="${E(key)}:back" aria-label="Earlier"${w.atStart ? " disabled" : ""}>‹</button><button type="button" data-act="ck-nav" data-v="${E(key)}:out" aria-label="Zoom out"${w.span >= w.full ? " disabled" : ""}>−</button><button type="button" data-act="ck-nav" data-v="${E(key)}:in" aria-label="Zoom in"${w.span <= Math.min(c.min || w.full, w.full) + 1 ? " disabled" : ""}>+</button><button type="button" data-act="ck-nav" data-v="${E(key)}:fwd" aria-label="Later"${w.atEnd ? " disabled" : ""}>›</button></div>`;
    const read = `<div class="bc-read" aria-live="polite"><span class="bc-t">${E(rd.time)}${atRaw == null && edge && c.latest ? E(c.latest) : ""}</span>${
      rd.vals.map((v) => `<span class="bc-v">${v.swc ? `<i class="${E(v.swc)}" style="${E(v.sw || "")}"></i>` : ""}${E(v.k)} <b>${E(v.v)}</b>${v.was != null ? `<span class="was">was ${E(v.was)}</span>` : ""}</span>`).join("")}${
      rd.tail ? `<span class="bc-v small wrap">${E(rd.tail)}</span>` : ""}</div>`;
    const snaps = c.snaps ? c.snaps(w) : Array.from({ length: 48 }, (_, k) => w.t0 + ((k + 0.5) * w.span) / 48);
    const label = c.snapLabel || ((t) => new Date(t * 1000).toLocaleString());
    const cross = rd.t >= w.t0 && rd.t <= w.t1 ? `<div class="cx" style="left:calc(var(--pl) + (100% - var(--pl) - var(--pr)) * ${w.f(rd.t).toFixed(4)})"></div>` : "";
    const dragging = this.g && this.g.key === key && this.g.drag;
    const changed = w.span < w.full || w.off > 0.5;
    const chips = (c.legend || []).map((g) => {
      const off = s.hidden.has(g.id);
      return `<button type="button" class="lg${off ? " off" : ""}" aria-pressed="${!off}" data-act="ck-series" data-v="${E(key)}:${E(g.id)}"><i class="${E(g.swc)}" style="${E(off ? "" : g.sw || "")}"></i>${E(g.label)}</button>`;
    }).join("");
    const hint = changed ? `<button type="button" class="btn sm quiet" data-act="ck-reset" data-v="${E(key)}">${E(c.resetWord || "Show the whole range")}</button>`
      : E(`${c.hint || "Tap the chart to read it"} · ‹ › to move, − + to zoom · or drag the chart`);
    return `<div class="chart"><div class="ck${c.cls ? ` ${c.cls}` : ""}">
      <div class="ck-top"><span class="small">${E(c.summary ? c.summary(w) : "")}</span><div class="ck-ctl">${nav}${c.controls || ""}</div></div>
      ${read}
      <div class="ck-stack${dragging ? " dragging" : ""}" data-ck="${E(key)}">
        ${c.panels(w)}
        ${cross}
        <div class="csnap">${snaps.map((t) => `<button type="button" data-act="ck-pick" data-v="${E(key)}:${Math.round(t)}" aria-label="Read ${E(label(t))}"></button>`).join("")}</div>
      </div>
      <div class="ck-xax">${c.axis ? c.axis(w) : ChartKit.axis(w)}</div>${c.after || ""}
    </div></div>
    <div class="legend"><span class="small lg-hint">Show:</span>${chips}${c.extras || ""}<span class="charthint">${hint}</span></div>`;
  }
}
// ===================================================== end of the Chart kit ======================

// =================================================================================================
// Period picker kit — the one period picker every chart page uses, as the Boiler's History had it:
// ‹ › step the period, the period button opens presets beside a two-month calendar (one month, as a
// sheet from the bottom, on a phone), and "vs" opens what to compare with. Self-contained, so it is
// copied whole between the Boiler, Room Thermostat and Underfloor heating pages: add PK_STYLES to the
// page's styles, make one `new PeriodKit({ render, tz })`, send it every click whose data-act starts
// with "pp-" and call `kit.place(root)` after each render. A picker is drawn with `kit.bar(key, cfg)`
// and read with `kit.sel(key, cfg)`; what it holds (the period, the comparison, an open panel and its
// draft) is kept per key in the kit, so a redraw keeps it. Days are Home Assistant's (tz()).
// cfg:
//   presets   the periods offered, in order: h6 h24 d3 (rolling up to now), today yesterday last7
//             last30 last90 month lastmonth since, custom (the calendar)
//   initial   the preset a fresh picker shows
//   compare   the comparisons offered, in order: previous before_module lastyear custom none; [] = none
//   first     the earliest day that can be picked (YYYY-MM-DD), or null
//   maxDays   the longest period in days, or null
//   since     the first day of "Since this module", or null (the preset is then off)
//   before    [first, last] days of "Before this module", or null (the comparison is then off)
//   yearDays  last year as this many days back (364 keeps the weekday); default the same date
//   note      (draft, isCompare) => words added to the panel's footer, or null
//   onChange  (sel) => …, after a period or a comparison is applied or stepped
// sel: { preset, label, rolling, hours (rolling) | null, days [first, last] | null, start, end (seconds),
//   cmp: { kind: previous | lastyear | before_module | custom | none, label, days [first, last] | null,
//   shiftDays (custom on hours: the same hours that many days before) | null, start, end (seconds) | null } }
// =================================================================================================
const PK_STYLES = `
.pk-bar{display:flex;flex-wrap:wrap;align-items:center;gap:10px}
.pk-group{position:relative;display:inline-flex;gap:4px;align-items:center;min-width:0}
.pk-vs{font:400 13px/1.45 Barlow,sans-serif;color:var(--muted)}
.pk-nav{height:28px;width:36px;padding:0;display:inline-flex;align-items:center;justify-content:center;border:1px solid var(--line);border-radius:2px;background:var(--raised);color:var(--ink);font:600 16px/1 Barlow,sans-serif;cursor:pointer;white-space:nowrap}
.pk-nav:disabled{color:var(--disabled);opacity:.45;cursor:default}
.pk-btn{height:36px;min-width:0;padding:0 32px 0 12px;background:var(--canvas);border:1px solid var(--line);border-radius:2px;font:600 14px/1 Barlow,sans-serif;color:var(--ink);position:relative;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;cursor:pointer;text-align:left}
.pk-btn::after{content:'▾';position:absolute;right:12px;top:50%;transform:translateY(-50%);color:var(--muted)}
.pk-nav:focus-visible,.pk-btn:focus-visible,.pk-act:focus-visible,.pk-presets button:focus-visible,.pk-grid button:focus-visible,.pk-mh button:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.pk-scrim{position:fixed;inset:0;z-index:29}
.pk-panel{position:absolute;top:calc(100% + 8px);left:0;z-index:30;display:grid;width:max-content;grid-template-columns:220px auto;background:var(--surface);border:1px solid var(--line);box-shadow:0 8px 24px rgba(0,0,0,.35);max-width:calc(100vw - 32px);text-align:left}
.pk-presets{display:flex;flex-direction:column;padding:8px;border-right:1px solid var(--line);gap:2px}
.pk-title{font:600 11px/1 Barlow,sans-serif;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);padding:8px 10px 6px}
.pk-presets button{display:flex;flex-direction:column;align-items:flex-start;gap:2px;text-align:left;padding:8px 10px;border:0;border-radius:2px;background:none;color:var(--ink);font:400 14px/1.2 Barlow,sans-serif;cursor:pointer}
.pk-presets button .meta{font-size:12px;color:var(--muted)}
.pk-presets button.on{background:var(--wash);box-shadow:inset 3px 0 0 var(--accent)}
.pk-presets button:disabled{color:var(--disabled);cursor:default}
.pk-presets button:disabled .meta{color:var(--disabled)}
.pk-cals{display:flex;flex-direction:column;min-width:0}
.pk-months{display:flex;gap:24px;padding:16px 20px}
.pk-mh{display:flex;align-items:center;justify-content:space-between;gap:8px;font:600 14px/1 Barlow,sans-serif;color:var(--ink);margin-bottom:12px;min-height:28px}
.pk-mh button{width:28px;height:28px;border:0;background:none;color:var(--ink);font-size:16px;cursor:pointer;border-radius:2px}
.pk-mh button:disabled{visibility:hidden}
.pk-month.second .pk-mh button[data-v$="|-1"]{visibility:hidden}
.pk-grid{display:grid;grid-template-columns:repeat(7,36px);gap:2px}
.pk-grid .dow{font:600 11px/1 Barlow,sans-serif;color:var(--muted);text-align:center;padding:6px 0}
.pk-grid button{height:36px;border:0;background:none;color:var(--ink);font:400 14px/1 Barlow,sans-serif;cursor:pointer;border-radius:2px;font-variant-numeric:tabular-nums}
.pk-grid button.in{background:var(--wash)}
.pk-grid button.end{background:var(--accent);color:var(--on-accent);font-weight:700}
.pk-grid button.today{box-shadow:inset 0 0 0 1px var(--line)}
.pk-grid button:disabled{color:var(--disabled);cursor:default}
.pk-grid .blank{visibility:hidden}
.pk-foot{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:12px 20px;border-top:1px solid var(--line)}
.pk-foot .pk-sel{min-width:0;flex:1 1 180px;font:400 13px/1.45 Barlow,sans-serif;color:var(--muted)}
.pk-act{height:28px;padding:0 12px;display:inline-flex;align-items:center;border:1px solid var(--line);border-radius:2px;background:var(--raised);color:var(--ink);font:600 13px/1 Barlow,sans-serif;cursor:pointer;white-space:nowrap}
.pk-act.quiet{background:transparent;border-color:transparent;color:var(--muted)}
.pk-act.primary{background:var(--accent);border-color:var(--accent);color:var(--on-accent)}
.pk-act:disabled{opacity:.45;cursor:default}
@container page (max-width:760px){
 .pk-panel{position:fixed;left:0;right:0;top:auto;bottom:0;width:auto;max-width:none;max-height:88vh;overflow:auto;grid-template-columns:1fr;border-radius:12px 12px 0 0;padding-bottom:env(safe-area-inset-bottom, 0px)}
 .pk-presets{flex-direction:row;flex-wrap:wrap;border-right:0;border-bottom:1px solid var(--line);gap:6px}
 .pk-title{width:100%}
 .pk-presets button{border:1px solid var(--line);padding:8px 12px}
 .pk-presets button .meta{display:none}
 .pk-months{justify-content:center;padding:16px}
 .pk-month.first{display:none}
 .pk-month.second .pk-mh button[data-v$="|-1"]:not(:disabled){visibility:visible}
 .pk-scrim{background:rgba(0,0,0,.5)}
 .pk-month{flex:1;max-width:420px}
 .pk-grid{grid-template-columns:repeat(7,minmax(36px,1fr))}
 .pk-foot{padding:12px 16px}
}
`;

class PeriodKit {
  /** host: { render(), tz() } — the page redraws itself and knows Home Assistant's time zone. */
  constructor(host) {
    this.host = host;
    this.st = {};
    this.cfg = {};
    this.open = null; // { key, which: "range" | "cmp", draft }
  }

  static PRESETS = {
    h6: ["Last 6 h", 6], h24: ["Last 24 h", 24], d3: ["Last 3 days", 72],
    today: ["Today"], yesterday: ["Yesterday"], last7: ["Last 7 days"], last30: ["Last 30 days"], last90: ["Last 90 days"],
    month: ["This month"], lastmonth: ["Last month"], since: ["Since this module"], custom: ["Custom range"],
  };

  static COMPARE = { previous: "Previous period", before_module: "Before this module ≈", lastyear: "Same period last year", custom: "Custom range", none: "Nothing" };

  static esc(v) {
    return String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  // ---- days as YYYY-MM-DD; noon keeps a day clear of DST edges -----------------------------------

  static dOf(iso) { return new Date(iso + "T12:00"); }
  static isoOf(d) { return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; }
  static addDays(iso, n) { const d = PeriodKit.dOf(iso); d.setDate(d.getDate() + n); return PeriodKit.isoOf(d); }
  static addMonths(iso, n) { const d = PeriodKit.dOf(iso); d.setDate(1); d.setMonth(d.getMonth() + n); return PeriodKit.isoOf(d); }
  static monthEnd(iso) { const d = PeriodKit.dOf(iso); d.setMonth(d.getMonth() + 1, 0); return PeriodKit.isoOf(d); }
  static daysIn(a, b) { return Math.round((PeriodKit.dOf(b) - PeriodKit.dOf(a)) / 86400000) + 1; }
  static minIso(a, b) { return a < b ? a : b; }
  static maxIso(a, b) { return a > b ? a : b; }
  static yearBack(iso) { const d = PeriodKit.dOf(iso); d.setFullYear(d.getFullYear() - 1); return PeriodKit.isoOf(d); }
  static dayMon(iso) { const d = PeriodKit.dOf(iso); return `${d.getDate()} ${d.toLocaleDateString([], { month: "short" })}`; }
  static monthName(iso, withYear) { return PeriodKit.dOf(iso).toLocaleDateString([], withYear ? { month: "long", year: "numeric" } : { month: "long" }); }

  /** "16 Nov", "10 – 16 Nov", "28 Oct – 3 Nov", "October" (a whole month), with the year when not this one. */
  static fmtRange(a, b, thisYear = String(new Date().getFullYear())) {
    const yr = !a.startsWith(thisYear) || !b.startsWith(thisYear);
    if (a === b) return PeriodKit.dayMon(a) + (yr ? ` ${a.slice(0, 4)}` : "");
    if (a.endsWith("-01") && b === PeriodKit.monthEnd(a)) return PeriodKit.monthName(a, yr);
    if (a.slice(0, 7) === b.slice(0, 7)) return `${PeriodKit.dOf(a).getDate()} – ${PeriodKit.dayMon(b)}${yr ? ` ${b.slice(0, 4)}` : ""}`;
    return `${PeriodKit.dayMon(a)} – ${PeriodKit.dayMon(b)}${yr ? ` ${b.slice(0, 4)}` : ""}`;
  }

  // ---- moments in Home Assistant's time zone ------------------------------------------------------

  static dayIn(t, tz) {
    try { return new Intl.DateTimeFormat("en-CA", { timeZone: tz || undefined, year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date(t * 1000)); }
    catch (_e) { return PeriodKit.isoOf(new Date(t * 1000)); }
  }

  static hmIn(t, tz) {
    try { return new Intl.DateTimeFormat("en-GB", { timeZone: tz || undefined, hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(new Date(t * 1000)); }
    catch (_e) { const d = new Date(t * 1000); return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`; }
  }

  /** Seconds at a day's midnight in a time zone; asking the zone's clock twice covers a DST edge. */
  static midnight(iso, tz) {
    const [y, mo, d] = iso.split("-").map(Number);
    const want = Date.UTC(y, mo - 1, d);
    try {
      const f = new Intl.DateTimeFormat("en-US", { timeZone: tz || undefined, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" });
      let t = want;
      for (let i = 0; i < 3; i++) {
        const p = Object.fromEntries(f.formatToParts(new Date(t)).map((x) => [x.type, x.value]));
        const wall = Date.UTC(Number(p.year), Number(p.month) - 1, Number(p.day), Number(p.hour) % 24, Number(p.minute), Number(p.second));
        if (!Number.isFinite(wall)) throw new Error("unreadable");
        if (wall === want) break;
        t += want - wall;
      }
      return t / 1000;
    } catch (_e) {
      return new Date(y, mo - 1, d).getTime() / 1000;
    }
  }

  /** "30 Nov 14:00 – 20:00", "29 Nov 14:00 – 30 Nov 14:00" */
  static fmtMoments(t0, t1, tz) {
    const a = PeriodKit.dayIn(t0, tz), b = PeriodKit.dayIn(t1, tz);
    const yr = b.slice(0, 4) !== PeriodKit.dayIn(Date.now() / 1000, tz).slice(0, 4) ? ` ${b.slice(0, 4)}` : "";
    return a === b ? `${PeriodKit.dayMon(a)}${yr} ${PeriodKit.hmIn(t0, tz)} – ${PeriodKit.hmIn(t1, tz)}`
      : `${PeriodKit.dayMon(a)} ${PeriodKit.hmIn(t0, tz)} – ${PeriodKit.dayMon(b)}${yr} ${PeriodKit.hmIn(t1, tz)}`;
  }

  // ---- state --------------------------------------------------------------------------------------

  tz() { return this.host.tz?.(); }
  today() { return PeriodKit.dayIn(Date.now() / 1000, this.tz()); }
  /** Now, to the minute: a question about a rolling period stays the same for a minute. */
  now() { return Math.floor(Date.now() / 60000) * 60; }

  state(key, cfg) {
    if (cfg) this.cfg[key] = cfg;
    const c = this.cfg[key] || {};
    if (!this.st[key]) {
      const p = c.initial || (c.presets || ["last7"])[0];
      this.st[key] = { period: this._periodOf(p, c) || { preset: "custom", start: this.today(), end: this.today() }, cmp: { kind: "none" } };
    }
    return this.st[key];
  }

  /** Set a picker from the page (a preset key, or {start, end} days), as if it had been applied. */
  set(key, { period, cmp } = {}, quiet = false) {
    const s = this.state(key), c = this.cfg[key] || {};
    if (period) s.period = typeof period === "string" ? this._periodOf(period, c) || s.period : { preset: "custom", ...period };
    if (cmp) s.cmp = typeof cmp === "string" ? { kind: cmp } : cmp;
    if (!quiet) this._changed(key);
  }

  _hours(preset) { return PeriodKit.PRESETS[preset]?.[1] || null; }

  /** A preset's period: rolling hours, or days; null when it cannot be had (Since, before a takeover). */
  _periodOf(preset, c) {
    if (this._hours(preset)) return { preset, hours: this._hours(preset) };
    const t = this.today(), A = PeriodKit.addDays, M = PeriodKit.addMonths;
    const r = {
      today: [t, t], yesterday: [A(t, -1), A(t, -1)], last7: [A(t, -6), t], last30: [A(t, -29), t], last90: [A(t, -89), t],
      month: [t.slice(0, 8) + "01", t], lastmonth: [M(t, -1), PeriodKit.monthEnd(M(t, -1))],
      since: c.since ? [c.since, t] : null,
    }[preset];
    return r ? { preset, start: r[0], end: r[1] } : null;
  }

  /** The period as moments: rolling hours end now; days run from the first midnight to the one after the last. */
  _window(p) {
    if (p.hours) { const end = this.now(); return [end - p.hours * 3600, end]; }
    if (p.t0 != null) return [p.t0, p.t1];
    const tz = this.tz();
    return [PeriodKit.midnight(p.start, tz), PeriodKit.midnight(PeriodKit.addDays(p.end, 1), tz)];
  }

  _periodLabel(p) {
    if (p.hours) return PeriodKit.PRESETS[p.preset][0];
    if (p.t0 != null) return PeriodKit.fmtMoments(p.t0, p.t1, this.tz());
    if (p.preset === "today" && p.start === this.today()) return "Today";
    if (p.preset === "yesterday") return "Yesterday";
    if (p.preset === "month") return PeriodKit.monthName(p.start);
    if (p.preset === "since") return `Since ${PeriodKit.dayMon(p.start)}`;
    return PeriodKit.fmtRange(p.start, p.end, this.today().slice(0, 4));
  }

  /** The comparison's days (days periods) or moments (hours), or null when there is none. */
  _cmpOf(cmp, p, c) {
    const kind = cmp.kind;
    if (kind === "none" || !kind) return null;
    const hours = p.hours || p.t0 != null;
    if (hours) {
      const [t0, t1] = this._window(p), len = t1 - t0;
      const back = (days) => ({ start: t0 - days * 86400, end: t1 - days * 86400, shiftDays: days });
      if (kind === "previous") return { start: t0 - len, end: t1 - len };
      if (kind === "lastyear") {
        const d = PeriodKit.dayIn(t1, this.tz());
        return back(c.yearDays || PeriodKit.daysIn(PeriodKit.yearBack(d), d) - 1);
      }
      if (kind === "custom" && cmp.start) return back(PeriodKit.daysIn(cmp.start, PeriodKit.dayIn(t1 - 1, this.tz())) - 1);
      if (kind === "before_module" && c.before) return { days: c.before };
      return null;
    }
    const n = PeriodKit.daysIn(p.start, p.end), A = PeriodKit.addDays;
    if (kind === "previous") return { days: [A(p.start, -n), A(p.start, -1)] };
    if (kind === "lastyear") return { days: c.yearDays ? [A(p.start, -c.yearDays), A(p.end, -c.yearDays)] : [PeriodKit.yearBack(p.start), PeriodKit.yearBack(p.end)] };
    if (kind === "custom" && cmp.start) return { days: [cmp.start, cmp.end] };
    if (kind === "before_module" && c.before) return { days: c.before };
    return null;
  }

  _cmpLabel(cmp, p, c) {
    const kind = cmp.kind || "none";
    if (kind === "custom") {
      const r = this._cmpOf(cmp, p, c);
      if (!r) return "Custom range";
      return r.days ? PeriodKit.fmtRange(...r.days, this.today().slice(0, 4)) : `Same hours on ${PeriodKit.dayMon(cmp.start)}`;
    }
    return PeriodKit.COMPARE[kind] || PeriodKit.COMPARE.previous;
  }

  /** What a picker shows, for the page's questions. */
  sel(key, cfg) {
    const s = this.state(key, cfg), c = this.cfg[key] || {}, p = s.period;
    const [start, end] = this._window(p);
    const allowed = c.compare || [];
    const kind = allowed.includes(s.cmp.kind) ? s.cmp.kind : "none";
    const r = kind === "none" ? null : this._cmpOf({ ...s.cmp, kind }, p, c);
    const tz = this.tz();
    const cmp = !r ? { kind: "none", label: PeriodKit.COMPARE.none, days: null, shiftDays: null, start: null, end: null }
      : { kind, label: this._cmpLabel({ ...s.cmp, kind }, p, c), days: r.days || null, shiftDays: r.shiftDays ?? null,
        start: r.days ? PeriodKit.midnight(r.days[0], tz) : r.start, end: r.days ? PeriodKit.midnight(PeriodKit.addDays(r.days[1], 1), tz) : r.end };
    return { preset: p.preset, label: this._periodLabel(p), rolling: !!p.hours, hours: p.hours || null,
      days: p.hours || p.t0 != null ? null : [p.start, p.end], start, end, cmp };
  }

  _changed(key) {
    const c = this.cfg[key];
    if (c?.onChange) c.onChange(this.sel(key));
  }

  // ---- clicks: pp-open (key|range|cmp), pp-close, pp-preset (key|preset), pp-day (key|iso),
  //      pp-month (key|±1), pp-apply (key), pp-step (key|±1) -------------------------------------

  click(act, v) {
    const i = v.indexOf("|");
    const key = i < 0 ? v : v.slice(0, i), arg = i < 0 ? "" : v.slice(i + 1);
    if (!this.cfg[key]) return;
    const o = this.open && this.open.key === key ? this.open : null, d = o?.draft;
    if (act === "pp-open") return this._openPanel(key, arg);
    if (act === "pp-close") { this.open = null; }
    else if (act === "pp-step") return this._step(key, Number(arg));
    else if (act === "pp-preset" && d) this._pickPreset(key, arg);
    else if (act === "pp-day" && d) this._pickDay(key, arg);
    else if (act === "pp-month" && d) d.month = PeriodKit.addMonths(d.month, Number(arg));
    else if (act === "pp-apply" && d) return this._apply(key);
    this.host.render();
  }

  _openPanel(key, which) {
    if (this.open && this.open.key === key && this.open.which === which) { this.open = null; this.host.render(); return; }
    const s = this.state(key), c = this.cfg[key], p = s.period, t = this.today();
    let draft;
    if (which === "range") {
      draft = p.hours ? { preset: p.preset, start: null, end: null, hours: p.hours }
        : p.t0 != null ? { preset: "custom", start: PeriodKit.dayIn(p.t0, this.tz()), end: PeriodKit.dayIn(p.t1 - 1, this.tz()) }
          : { preset: p.preset, start: p.start, end: p.end };
    } else {
      const kind = (c.compare || []).includes(s.cmp.kind) ? s.cmp.kind : "none";
      const r = this._cmpOf({ ...s.cmp, kind }, p, c);
      draft = { preset: kind, start: r?.days?.[0] || (kind === "custom" ? s.cmp.start : null) || null, end: r?.days?.[1] || (kind === "custom" ? s.cmp.end : null) || null };
    }
    draft.half = false;
    draft.month = (draft.end || t).slice(0, 8) + "01";
    this.open = { key, which, draft };
    this.host.render();
  }

  _single(key) {
    // A comparison for a period of hours is the same hours on another day: one day is picked.
    const p = this.state(key).period;
    return this.open?.which === "cmp" && (p.hours || p.t0 != null);
  }

  _pickPreset(key, k) {
    const d = this.open.draft, c = this.cfg[key], p = this.state(key).period;
    d.preset = k; d.half = false; d.hours = null;
    if (this.open.which === "range") {
      const r = this._periodOf(k, c);
      if (r?.hours) { d.hours = r.hours; d.start = d.end = null; }
      else if (r) { d.start = r.start; d.end = r.end; d.month = r.end.slice(0, 8) + "01"; }
    } else if (k === "none") {
      d.start = d.end = null;
    } else if (k !== "custom") {
      const r = this._cmpOf({ kind: k }, p, c);
      if (r?.days) { d.start = r.days[0]; d.end = r.days[1]; d.month = d.end.slice(0, 8) + "01"; }
      else if (r) { d.start = d.end = PeriodKit.dayIn(r.end - 1, this.tz()); d.month = d.end.slice(0, 8) + "01"; }
    }
  }

  _pickDay(key, iso) {
    const d = this.open.draft, c = this.cfg[key];
    if (this._single(key)) { d.start = d.end = iso; d.half = false; }
    else if (d.half && d.start) {
      let a = PeriodKit.minIso(d.start, iso), b = PeriodKit.maxIso(d.start, iso);
      if (c.maxDays && PeriodKit.daysIn(a, b) > c.maxDays) { if (iso < d.start) a = PeriodKit.addDays(b, -(c.maxDays - 1)); else b = PeriodKit.addDays(a, c.maxDays - 1); }
      d.start = a; d.end = b; d.half = false;
    } else { d.start = d.end = iso; d.half = true; }
    d.preset = "custom"; d.hours = null;
  }

  _apply(key) {
    const o = this.open, d = o.draft, s = this.state(key);
    if (o.which === "range") {
      if (d.hours) s.period = { preset: d.preset, hours: d.hours };
      else if (d.start) s.period = { preset: d.preset, start: d.start, end: d.end };
      else return;
    } else {
      if (d.preset === "custom" && !d.start) return;
      s.cmp = d.preset === "custom" ? { kind: "custom", start: d.start, end: d.end } : { kind: d.preset };
    }
    this.open = null;
    this._changed(key);
    this.host.render();
  }

  /** ‹ › a period's length earlier or later: a month by months, rolling hours to the hours before. */
  _step(key, dir) {
    const s = this.state(key), c = this.cfg[key], p = s.period, t = this.today();
    if (p.hours || p.t0 != null) {
      const [t0, t1] = this._window(p), len = t1 - t0, now = this.now();
      if (dir > 0 && t1 >= now) return;
      const a = t0 + dir * len, b = t1 + dir * len;
      // Back at now: the rolling preset it came from again.
      s.period = b >= now - 60 ? { preset: p.from || p.preset, hours: len / 3600 } : { preset: "moments", from: p.from || p.preset, t0: a, t1: b };
    } else {
      let start, end;
      if (p.start.endsWith("-01") && (p.end === PeriodKit.monthEnd(p.start) || p.preset === "month")) {
        start = PeriodKit.addMonths(p.start, dir);
        end = PeriodKit.minIso(PeriodKit.monthEnd(start), t);
      } else {
        const n = PeriodKit.daysIn(p.start, p.end);
        start = PeriodKit.addDays(p.start, dir * n);
        end = PeriodKit.addDays(p.end, dir * n);
      }
      if (start > t || (dir < 0 && c.first && end < c.first)) return;
      end = PeriodKit.minIso(end, t);
      const preset = (c.presets || []).filter((k) => !this._hours(k) && k !== "custom")
        .find((k) => { const r = this._periodOf(k, c); return r && r.start === start && r.end === end; }) || "custom";
      s.period = { preset, start, end };
    }
    this.open = null;
    this._changed(key);
    this.host.render();
  }

  // ---- drawing ------------------------------------------------------------------------------------

  /** The picker: ‹ period › and, when comparisons are offered, "vs" and the comparison. */
  bar(key, cfg) {
    const s = this.state(key, cfg), c = this.cfg[key], p = s.period, E = PeriodKit.esc;
    const o = this.open && this.open.key === key ? this.open.which : null;
    const t = this.today();
    const atEnd = p.hours || (p.t0 != null ? false : p.end >= t);
    const atStart = !p.hours && p.t0 == null && c.first && p.start <= c.first;
    const sel = this.sel(key);
    const cmp = (c.compare || []).length ? `<span class="pk-vs">vs</span>
      <div class="pk-group"><button type="button" class="pk-btn" data-act="pp-open" data-v="${E(key)}|cmp" aria-label="Compare with: ${E(sel.cmp.label)}" aria-haspopup="dialog" aria-expanded="${o === "cmp"}">${E(sel.cmp.label)}</button>${o === "cmp" ? this._panel(key) : ""}</div>` : "";
    return `<div class="pk-bar" data-pk="${E(key)}">
      <div class="pk-group"><button type="button" class="pk-nav" data-act="pp-step" data-v="${E(key)}|-1" aria-label="Previous period" ${atStart ? "disabled" : ""}>‹</button>
        <button type="button" class="pk-btn" data-act="pp-open" data-v="${E(key)}|range" aria-label="Period: ${E(sel.label)}" aria-haspopup="dialog" aria-expanded="${o === "range"}">${E(sel.label)}</button>
        <button type="button" class="pk-nav" data-act="pp-step" data-v="${E(key)}|1" aria-label="Next period" ${atEnd ? "disabled" : ""}>›</button>${o === "range" ? this._panel(key) : ""}</div>${cmp}</div>`;
  }

  _panel(key) {
    const o = this.open, d = o.draft, isCmp = o.which === "cmp", c = this.cfg[key], p = this.state(key).period;
    const t = this.today(), tz = this.tz(), E = PeriodKit.esc, K = E(key);
    const first = c.first || null;
    const thisYear = t.slice(0, 4);
    const fr = (a, b) => PeriodKit.fmtRange(a, b, thisYear);
    let presets;
    if (isCmp) {
      presets = (c.compare || []).map((k) => {
        if (k === "none") return [k, "Nothing", "this period only"];
        if (k === "custom") return [k, "Custom range", this._single(key) ? "the same hours on a day you pick" : "pick on the calendar"];
        const r = this._cmpOf({ kind: k }, p, c);
        if (k === "before_module") return [k, "Before this module", r ? `${fr(...r.days)} · estimated` : "this module has not taken over yet", !r];
        const early = r && first && (r.days ? r.days[0] : PeriodKit.dayIn(r.start, tz)) < first;
        const what = !r ? "" : r.days ? fr(...r.days) : PeriodKit.fmtMoments(r.start, r.end, tz);
        if (k === "lastyear") return [k, "Same period last year", early || !r ? "not enough data yet" : what, early || !r];
        return [k, "Previous period", `${what} · same length`];
      });
    } else {
      presets = (c.presets || []).map((k) => {
        const label = PeriodKit.PRESETS[k]?.[0] || k;
        if (k === "custom") return [k, label, "pick on the calendar"];
        const r = this._periodOf(k, c);
        if (!r) return [k, label, "this module has not taken over yet", true];
        if (r.hours) return [k, label, "up to now"];
        const meta = k === "since" ? `from ${PeriodKit.dayMon(r.start)}` : k === "lastmonth" ? PeriodKit.monthName(r.start) : fr(r.start, r.end);
        return [k, label, meta];
      });
    }
    const title = isCmp ? "Compare with" : "Show";
    const presetHtml = presets.map(([k, label, meta, dis]) =>
      `<button type="button" class="${d.preset === k ? "on" : ""}" data-act="pp-preset" data-v="${K}|${k}" ${dis ? "disabled" : ""}><span>${E(label)}</span><span class="meta">${E(meta)}</span></button>`).join("");

    // While a range is half picked, days that would make it longer than maxDays are off.
    const far = (iso) => c.maxDays && d.half && d.start && PeriodKit.daysIn(PeriodKit.minIso(iso, d.start), PeriodKit.maxIso(iso, d.start)) > c.maxDays;
    // The same hours on another day: the day these hours end on, or a later one, is not another day.
    const lastDay = this._single(key) ? PeriodKit.dayIn(this._window(p)[1] - 1, tz) : null;
    const month = (m, cls, navPrev, navNext) => {
      const offset = (PeriodKit.dOf(m).getDay() + 6) % 7, last = PeriodKit.monthEnd(m);
      const cells = [];
      for (let i = 0; i < offset; i++) cells.push(`<span class="blank"></span>`);
      for (let iso = m; iso <= last; iso = PeriodKit.addDays(iso, 1)) {
        const off = iso > t || (first && iso < first) || far(iso) || (lastDay && iso >= lastDay);
        let mark = "";
        if (!off && d.start && iso >= d.start && iso <= d.end) mark = iso === d.start || iso === d.end ? "end" : "in";
        cells.push(`<button type="button" class="${mark}${iso === t ? " today" : ""}" data-act="pp-day" data-v="${K}|${iso}" aria-label="${E(PeriodKit.dayMon(iso))}" ${off ? "disabled" : ""}>${PeriodKit.dOf(iso).getDate()}</button>`);
      }
      const back = `<button type="button" data-act="pp-month" data-v="${K}|-1" aria-label="Earlier month" ${!navPrev ? "disabled" : ""}>‹</button>`;
      const fwd = `<button type="button" data-act="pp-month" data-v="${K}|1" aria-label="Later month" ${!navNext ? "disabled" : ""}>›</button>`;
      return `<div class="pk-month${cls}"><div class="pk-mh">${back}<span>${E(PeriodKit.monthName(m, true))}</span>${fwd}</div><div class="pk-grid">${
        ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"].map((w) => `<span class="dow">${w}</span>`).join("")}${cells.join("")}</div></div>`;
    };
    // Two months, ending at the one in view; on a phone only the later one shows.
    const firstMonth = first ? first.slice(0, 8) + "01" : null, thisMonth = t.slice(0, 8) + "01";
    const later = PeriodKit.minIso(d.month, thisMonth), earlier = PeriodKit.addMonths(later, -1);
    const canBack = (m) => !firstMonth || PeriodKit.addMonths(m, -1) >= firstMonth;
    const months = month(earlier, " first", canBack(earlier), false) + month(later, " second", canBack(later) || canBack(earlier), later < thisMonth);

    let selText;
    if (isCmp && d.preset === "none") selText = "No comparison";
    else if (!isCmp && d.hours) selText = `${PeriodKit.PRESETS[d.preset][0]} · up to now`;
    else if (this._single(key) && (d.start || d.preset !== "custom")) {
      const r = this._cmpOf(d.preset === "custom" ? { kind: "custom", start: d.start } : { kind: d.preset }, p, c);
      selText = !r ? "No comparison" : r.days ? `${fr(...r.days)} · ${PeriodKit.daysIn(...r.days)} days`
        : `${PeriodKit.fmtMoments(r.start, r.end, tz)} · ${d.preset === "previous" ? "same length" : "the same hours"}`;
    } else if (!d.start) selText = isCmp && !this._single(key) ? "No comparison" : "Tap a day";
    else if (d.half) selText = `${PeriodKit.dayMon(d.start)} · tap another day for a range`;
    else { const n = PeriodKit.daysIn(d.start, d.end); selText = `${fr(d.start, d.end)} · ${n} ${n === 1 ? "day" : "days"}`; }
    const note = c.note && d.start && !(isCmp && d.preset === "none") ? c.note(d, isCmp) || "" : "";
    const ready = isCmp ? d.preset !== "custom" || !!d.start : !!(d.hours || d.start);
    return `<div class="pk-scrim" data-act="pp-close" data-v="${K}"></div><div class="pk-panel${isCmp ? " cmp" : ""}" role="dialog" aria-label="${title}">
      <div class="pk-presets"><div class="pk-title">${title}</div>${presetHtml}</div>
      <div class="pk-cals"><div class="pk-months">${months}</div>
        <div class="pk-foot"><span class="pk-sel">${E(selText + note)}</span><button type="button" class="pk-act quiet" data-act="pp-close" data-v="${K}">Cancel</button><button type="button" class="pk-act primary" data-act="pp-apply" data-v="${K}" ${ready ? "" : "disabled"}>Apply</button></div></div></div>`;
  }

  /** After a render: an open panel is moved left until it sits on the screen (the phone sheet is full width). */
  place(root) {
    const vw = window.innerWidth || document.documentElement.clientWidth;
    for (const panel of root.querySelectorAll(".pk-panel")) {
      panel.style.transform = "";
      if (getComputedStyle(panel).position === "fixed") continue;
      const box = panel.getBoundingClientRect();
      const over = box.right - (vw - 16);
      const shift = over > 0 ? Math.max(over, 0) : 0;
      const left = box.left - shift;
      const fix = left < 16 ? shift - (16 - left) : shift;
      if (fix > 0) panel.style.transform = `translateX(-${Math.ceil(fix)}px)`;
    }
  }
}
// ===================================================== end of the Period picker kit ===============

// =================================================================================================
// Links kit — the Linked modules section, the same on the Boiler, Underfloor heating and Room
// Thermostat pages (canvas v67, prop `links`). Self-contained, copied whole between the three pages:
// add LK_STYLES to the page's styles, make one `new LinksKit({ self, ws, link, unlink, render })`,
// call `kit.watch(shown)` on every render (it loads `<domain>/links` while shown, every 10 s), draw
// `kit.html()` where the section goes, and send it every click whose data-act starts with "lk-".
// =================================================================================================
const LK_STYLES = `
.sl.lk-sl{gap:10px;height:auto;min-height:20px;overflow:visible;flex-wrap:wrap;white-space:normal}
.lk-iw{position:relative;display:inline-flex;align-items:center;letter-spacing:0;text-transform:none}
.lk-i{width:20px;height:20px;padding:0;border-radius:50%;border:1px solid var(--line);background:transparent;color:var(--muted);font:600 12px/1 Barlow,sans-serif;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;position:relative}
.lk-i::before{content:'';position:absolute;inset:-12px}
.lk-i:hover,.lk-i[aria-expanded="true"]{border-color:var(--accent);color:var(--accent-ink)}
.lk-i:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.lk-pop{position:absolute;top:calc(100% + 8px);left:-8px;z-index:30;width:max-content;max-width:min(320px,calc(100vw - 32px));background:var(--raised);border:1px solid var(--line);border-radius:2px;padding:12px 14px;display:flex;flex-direction:column;gap:6px;font:400 13px/1.45 Barlow,sans-serif;color:var(--ink);white-space:normal;text-align:left;box-shadow:0 8px 24px rgba(0,0,0,.35)}
.lk-pop b{font-weight:600}
.lk-row{display:flex;flex-direction:column;gap:10px;padding:16px 20px}
.lk-row + .lk-row{border-top:1px solid var(--line)}
.lk-head{display:flex;align-items:center;flex-wrap:wrap;gap:8px 12px}
.lk-head .spacer{flex:1}
.lk-name{font:600 15px/1.2 Barlow}
.lk-pill{min-width:0}
.lk-sec{display:inline-flex;align-items:center;gap:6px;font:400 12px/1 Barlow;color:var(--muted)}
.lk-sec i{width:9px;height:7px;border:1.5px solid var(--ok);border-radius:1px;position:relative;margin-top:4px}
.lk-sec i::before{content:'';position:absolute;left:50%;transform:translateX(-50%);top:-6px;width:5px;height:5px;border:1.5px solid var(--ok);border-bottom:0;border-radius:3px 3px 0 0}
.lk-flows{display:flex;flex-direction:column;gap:6px}
.lk-flows.off{opacity:.6}
.lk-flow{display:grid;grid-template-columns:170px minmax(0,1fr);gap:12px;font:400 14px/1.45 Barlow;color:var(--ink)}
.lk-dir{font:600 12px/1.6 Barlow;color:var(--muted)}
.lk-note{font:400 13px/1.45 Barlow;color:var(--pending)}
.lk-tip{font:400 12px/1.4 Barlow;color:var(--muted)}
.lk-facts{display:flex;flex-wrap:wrap;gap:4px 16px;font:400 12px/1.4 Barlow;color:var(--muted)}
.lk-facts span + span::before{content:'·';margin-right:16px;margin-left:-8px;color:var(--disabled)}
.lk-confirm{display:flex;flex-wrap:wrap;align-items:center;gap:10px 16px;padding:12px 14px;background:var(--wash);box-shadow:inset 3px 0 0 var(--accent)}
.lk-ct{flex:1 1 280px;display:flex;flex-direction:column;gap:4px;font:400 13px/1.45 Barlow;color:var(--ink)}
.lk-ct b{font-weight:600;font-size:14px}
.lk-cb{display:flex;gap:8px;margin-left:auto}
.btn.lk-unlink{background:transparent;border-color:var(--danger);color:var(--danger)}
@container page (max-width:760px){
 .lk-row{padding:14px 16px}
 /* The (i) ends the heading on a phone: the popover opens leftwards, so it stays on screen
    (the canvas opens it rightwards, past the screen edge). */
 .lk-pop{left:auto;right:-8px}
 .lk-head > .btn{margin-left:auto}
 .lk-flow{grid-template-columns:minmax(0,1fr);gap:2px}
 .lk-facts span + span::before{display:none}
 .lk-facts{flex-direction:column}
}
`;

const LK_DOMAINS = { rt: "room_thermostat", boiler: "ebus_boiler", ufh: "underfloor_heating" };
const LK_KEYS = { room_thermostat: "rt", ebus_boiler: "boiler", underfloor_heating: "ufh" };
const LK_NAMES = { rt: "Room Thermostat", boiler: "Boiler", ufh: "Underfloor heating" };
// What flows, per direction: LK_FLOW[from][to]. Wording from the canvas, verbatim.
const LK_FLOW = {
  rt: { boiler: "Rooms that want heat ask the Boiler for it every minute. The Boiler picks the flow temperature; the warmest request wins.",
    ufh: "Rooms heated by the floor tell Underfloor heating when they want heat; it opens their loops." },
  boiler: { rt: "The Boiler reports its state and the flow it is sending, so each room can show whether heat is on its way.",
    ufh: "The Boiler reports its flow and burner state, so Underfloor heating can check the floor got warm water." },
  ufh: { rt: "Underfloor heating reports which loops are open and how warm the floor water is, room by room.",
    boiler: "While any loop is open, Underfloor heating asks the Boiler for the floor’s water temperature." },
};
// How the receiving side treats requests (shown on the receiving page).
const LK_RECV = {
  boiler: { rt: "Room Thermostat’s rooms ask for heat. Requests stop counting after 10 min without a renewal.",
    ufh: "Underfloor heating asks for floor water while loops are open. Requests stop counting after 10 min without a renewal." },
  ufh: { rt: "Room Thermostat tells each loop’s areas when they want heat. With no news for 10 min a loop counts as no demand and closes." },
};
const LK_UNLINK = {
  "rt-boiler": "Rooms will stop asking the Boiler for heat. The boiler then runs on its own settings.",
  "rt-ufh": "Rooms will stop telling Underfloor heating when they want heat. Its loops then stay as you set them on its page.",
  "boiler-rt": "Room Thermostat’s rooms will stop asking for heat. The boiler then runs on its own settings unless Underfloor heating asks.",
  "boiler-ufh": "Underfloor heating will stop asking for floor water. The floor then only gets heat when something else makes the boiler run.",
  "ufh-rt": "Rooms will stop opening and closing loops. Loops then stay as you set them on this page; the supply guard still applies.",
  "ufh-boiler": "The floor will stop asking the Boiler for water. Loops can still open, but the boiler only runs when something else asks.",
};
const LK_INFO = "Modules talk to each other only through Home Assistant, never directly. Only a Home Assistant admin can link or unlink them. Every request has to be renewed; one that is not renewed within 10 minutes stops counting. The module that receives a request always applies its own safety limits, whatever it is asked.";
const lkEsc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

class LinksKit {
  /** self: "rt" | "boiler" | "ufh"; ws(msg) → Promise (throws on error); link(domain), unlink(domain) → Promise. */
  constructor({ self, ws, link, unlink, render }) {
    Object.assign(this, { self, ws, link, unlink, render });
    this.data = null;
    this.info = false;
    this.confirm = null; // the domain whose Unlink is being confirmed
    this.busy = null;
    this.err = {};
    this._timer = null;
  }

  /** Loads while shown, again every 10 s for the ages; stops when hidden. Cheap to call on every render. */
  watch(shown) {
    if (shown && !this._timer) {
      this.load();
      this._timer = setInterval(() => this.load(), 10000);
    } else if (!shown && this._timer) {
      clearInterval(this._timer);
      this._timer = null;
      this.info = false;
      this.confirm = null;
    }
  }

  stop() { this.watch(false); }

  async load() {
    try {
      this.data = await this.ws({ type: `${LK_DOMAINS[this.self]}/links` });
      this.err.load = null;
    } catch (err) {
      this.err.load = err?.message || String(err);
    }
    this.render();
  }

  static ago(at, now) {
    const s = Math.max(0, Math.round(now - at));
    return s < 60 ? `${s} s ago` : s < 3600 ? `${Math.floor(s / 60)} min ago` : `${Math.floor(s / 3600)} h ago`;
  }

  /** What came across the link lately, in the pair's words (the same on both of its pages). */
  facts(o, m, now) {
    const f = m.facts || {};
    const pair = [this.self, o].sort().join("-");
    const n = f.count ?? 0;
    if (pair === "boiler-rt") {
      return `${f.at ? "Last request " + LinksKit.ago(f.at, now) : "No request yet"} · ${n ? `${n} ${n === 1 ? "room" : "rooms"} asking` : "no rooms asking"}`;
    }
    if (pair === "rt-ufh") {
      return `${f.at ? "Last update " + LinksKit.ago(f.at, now) : "No update yet"} · ${n ? `${n} ${n === 1 ? "area wants" : "areas want"} heat` : "no areas want heat"}`;
    }
    return `${f.at ? "Last request " + LinksKit.ago(f.at, now) : "No request yet"} · ${typeof f.flow === "number" ? `asking ${Math.round(f.flow)} °C` : "not asking now"}`;
  }

  html() {
    const self = this.self;
    const head = `<div class="sl lk-sl">Linked modules <span class="est">— what each module sends and receives</span><span class="lk-iw"><button type="button" class="lk-i" aria-label="How linking works" aria-expanded="${this.info}" data-act="lk-info">i</button>${this.info
      ? `<div class="dd-scrim" data-act="lk-info-close"></div><div class="lk-pop" role="dialog"><b>How linking works</b><span>${LK_INFO}</span></div>` : ""}</span></div>`;
    if (!this.data) {
      return `<section>${head}<div class="band"><div class="lk-row"><div class="${this.err.load ? "lk-note" : "lk-dir"}">${lkEsc(this.err.load || "Loading…")}</div></div></div></section>`;
    }
    const now = Date.now() / 1000;
    const rows = this.data.modules.map((m) => {
      const o = LK_KEYS[m.domain];
      if (!o) return "";
      const status = m.state;
      const linked = status === "linked";
      const confirm = this.confirm === m.domain && linked;
      const pill = { linked: "Linked", none: "Not linked", missing: "Not installed", update: "Update needed" }[status];
      const pillCls = "status " + (linked ? "online" : status === "update" ? "waiting" : "offline") + " lk-pill";
      const note = status === "none" ? "Not linked: nothing flows between the two. Link them to start."
        : status === "missing" ? `${LK_NAMES[o]} is not installed in Home Assistant. Install it from HACS, then link it here.`
        : status === "update" ? `Needs ${LK_NAMES[o]} ${m.needs} or newer (installed: ${m.version}). Nothing flows until it is updated.` : "";
      const flows = status === "missing" ? "" : `<div class="lk-flows${linked ? "" : " off"}">${[
        ["To " + LK_NAMES[o], LK_FLOW[self][o]],
        ["From " + LK_NAMES[o], (LK_RECV[self] && LK_RECV[self][o]) || LK_FLOW[o][self]],
      ].map(([dir, text]) => `<div class="lk-flow"><span class="lk-dir">${dir}</span><span>${text}</span></div>`).join("")}</div>`;
      const busy = this.busy === m.domain;
      const act = linked ? ["Unlink", "btn sm quiet", "lk-ask"] : status === "none" ? [busy ? "Linking…" : "Link", "btn sm", "lk-link"]
        : [status === "missing" ? "How to install" : "Update in HACS", "btn sm", "lk-hacs"];
      const facts = linked ? `<div class="lk-facts"><span>${lkEsc(this.facts(o, m, now))}</span><span>${LK_NAMES[self]} ${lkEsc(this.data.version)} · ${LK_NAMES[o]} ${lkEsc(m.version)}</span></div>` : "";
      // Older than it could be, though everything flows: what updating it adds.
      const tip = linked && m.newer ? `<div class="lk-tip">${LK_NAMES[o]} ${lkEsc(m.newer.version)} or newer adds ${lkEsc(m.newer.what)}.</div>` : "";
      const err = this.err[m.domain] ? `<div class="lk-note" role="alert">${lkEsc(this.err[m.domain])}</div>` : "";
      const title = `Unlink ${LK_NAMES[o]}?`;
      return `<div class="lk-row" data-lk="${m.domain}">
        <div class="lk-head"><span class="lk-name">${LK_NAMES[o]}</span><span class="${pillCls}">${pill}</span>${linked
          ? `<span class="lk-sec"><i aria-hidden="true"></i>Only admins can change this link</span>` : ""}<span class="spacer"></span>${confirm ? ""
          : `<button class="${act[1]}" data-act="${act[2]}" data-v="${m.domain}"${busy ? " disabled" : ""}>${act[0]}</button>`}</div>
        ${flows}${note ? `<div class="lk-note">${lkEsc(note)}</div>` : ""}${tip}${facts}${err}
        ${confirm ? `<div class="lk-confirm" role="alertdialog" aria-label="${title}"><div class="lk-ct"><b>${title}</b><span>${LK_UNLINK[self + "-" + o]}</span></div>
          <div class="lk-cb"><button class="btn sm quiet" data-act="lk-keep" data-v="${m.domain}">Keep linked</button><button class="btn sm lk-unlink" data-act="lk-unlink" data-v="${m.domain}"${busy ? " disabled" : ""}>Unlink</button></div></div>` : ""}
      </div>`;
    }).join("");
    return `<section>${head}<div class="band">${rows}</div></section>`;
  }

  async click(act, v) {
    if (act === "lk-info") this.info = !this.info;
    else if (act === "lk-info-close") this.info = false;
    else if (act === "lk-ask") { this.confirm = v; this.err[v] = null; }
    else if (act === "lk-keep") this.confirm = null;
    else if (act === "lk-hacs") {
      // HACS is where every module is installed and updated.
      history.pushState(null, "", "/hacs/dashboard");
      window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
      return;
    } else if (act === "lk-link" || act === "lk-unlink") {
      this.busy = v;
      this.err[v] = null;
      this.render();
      try {
        await (act === "lk-link" ? this.link(v) : this.unlink(v));
        this.confirm = null;
      } catch (err) {
        this.err[v] = err?.message || String(err);
      }
      this.busy = null;
      await this.load();
      return;
    }
    this.render();
  }
}

class UnderfloorHeatingPage extends HTMLElement {
  constructor() {
    super();
    this._root = this.attachShadow({ mode: "open" });
    this._s = { tab: tabFromHash() || "Now", setup: null, openInfo: null, openDd: null };
    this._data = null;
    // The Chart kit keeps what each chart shows (zoom, the moment read, hidden series) across redraws.
    this._ck = new ChartKit({ render: () => this._render() });
    // The Period picker kit keeps each picker's period and comparison: History ("hx") and the floor's request ("ax").
    this._pk = new PeriodKit({ render: () => this._render(), tz: () => this._tz() });
    // The Links kit: Settings · Linked modules.
    this._lk = new LinksKit({ self: "ufh", render: () => this._render(), ws: (msg) => this._hass.callWS(msg),
      link: (domain) => this._hass.callWS({ type: "underfloor_heating/link", domain }),
      unlink: (domain) => this._hass.callWS({ type: "underfloor_heating/unlink", domain }) });
    this._settings = null;
    this._draft = null;
    this._error = null;
    this._root.addEventListener("click", (e) => {
      const sb = e.target.closest(".sb");
      if (sb) { if (e.detail === 0) this._stepBy(sb, Number(sb.dataset.sb)); return; }
      this._click(e);
    });
    this._root.addEventListener("pointerdown", (e) => { if (e.target.closest(".sb")) this._holdStart(e); else this._ck.down(e); });
    for (const ev of ["pointerup", "pointercancel", "pointerleave"]) this._root.addEventListener(ev, () => this._holdStop());
    this._onHash = () => { const t = tabFromHash(); if (t && t !== this._s.tab) this._set({ tab: t }); };
    this._fieldErr = null;
    this._root.addEventListener("pointermove", (e) => this._ck.move(e));
    this._root.addEventListener("pointerup", (e) => this._ck.up(e));
    this._root.addEventListener("pointercancel", (e) => this._ck.up(e));
    this._root.addEventListener("wheel", (e) => this._ck.wheel(e), { passive: false });
    this._root.addEventListener("dblclick", (e) => this._ck.dbl(e));
    this._root.addEventListener("input", (e) => this._input(e));
    this._root.addEventListener("change", (e) => this._input(e));
    this._root.addEventListener("focusin", (e) => {
      const key = e.target?.dataset?.ac;
      if (key && this._s.acOpen !== key) { this._s.acOpen = key; this._s.acq = ""; this._s.acHi = 0; this._render(); }
    });
    this._root.addEventListener("keydown", (e) => this._acKey(e));
  }

  set hass(value) {
    const first = !this._hass;
    this._hass = value;
    if (first && this.isConnected) this._connect();
  }

  get hass() {
    return this._hass;
  }

  set narrow(_v) {}
  set route(_v) {}
  set panel(_v) {}

  connectedCallback() {
    installFonts();
    window.addEventListener("hashchange", this._onHash);
    if (this._hass) this._connect();
    this._render();
  }

  disconnectedCallback() {
    window.removeEventListener("hashchange", this._onHash);
    this._lk.stop();
    this._holdStop();
    if (this._unsub) this._unsub.then((u) => u()).catch(() => {});
    this._unsub = null;
  }

  async _connect() {
    if (this._unsub) return;
    this._unsub = this._hass.connection.subscribeMessage((data) => {
      this._data = data;
      if (this._error === LOST) this._error = null;
      if (!this._editing()) this._render();
    }, { type: "underfloor_heating/subscribe" });
    await this._loadSettings();
  }

  async _loadSettings() {
    try {
      this._settings = await this._hass.callWS({ type: "underfloor_heating/settings/get" });
      await this._loadAreas();
      if (this._s.tab === "Settings") this._draft = this._freshDraft();
      else if (this._s.setup) this._draft = JSON.parse(JSON.stringify(this._settings));
    } catch (err) {
      this._error = errText(err);
    }
    this._render();
  }

  _editing() {
    const a = this._root.activeElement;
    return a && (a.tagName === "INPUT" || a.tagName === "SELECT");
  }

  _set(patch) {
    Object.assign(this._s, patch);
    if (patch.tab && location.hash.slice(1).toLowerCase() !== patch.tab.toLowerCase()) {
      try { history.replaceState(history.state, "", location.pathname + location.search + "#" + patch.tab.toLowerCase()); } catch (_e) { /* an embedding that forbids it */ }
    }
    if (patch.tab === "Settings") this._draft = this._settings ? this._freshDraft() : null;
    this._render();
  }

  async _ws(msg) {
    try {
      this._error = null;
      return await this._hass.callWS(msg);
    } catch (err) {
      this._error = errText(err);
      this._render();
      return null;
    }
  }

  // ---- events ---------------------------------------------------------

  _click(e) {
    const el = e.target.closest("[data-act]");
    if (!el || el.disabled) return;
    if (el.tagName === "A" && el.getAttribute("href") === "#") e.preventDefault();
    const act = el.dataset.act;
    const v = el.dataset.v;
    if (act === "ha-menu") { this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true })); return; }
    if (act.startsWith("ck-")) { this._ck.click(act, v); return; }
    if (act.startsWith("pp-")) { this._pk.click(act, v); return; }
    if (act.startsWith("lk-")) { this._lk.click(act, v); return; }
    if (act === "noop") return;
    if (act === "tab") this._set({ tab: v, setup: null, openInfo: null, openDd: null });
    else if (act === "info") this._set({ openInfo: this._s.openInfo === v ? null : v });
    else if (act === "close") this._set({ openInfo: null });
    else if (act === "dd") this._set({ openDd: this._s.openDd === v ? null : v, openInfo: null });
    else if (act === "dd-close") this._set({ openDd: null });
    else if (act === "dd-pick") { const i = v.lastIndexOf("|"); this._s.openDd = null; this._ddPick(v.slice(0, i), v.slice(i + 1)); }
    else if (act === "ask-mode" && this._draft) { const st = this._draft.settings; st.ask_mode = v; if (v === "fixed" && st.ask_fixed == null) st.ask_fixed = this._data?.ask?.fixed ?? st.mixing + st.floor_margin; this._render(); }
    else if (act === "goto-err") this._gotoErr();
    else if (act === "ak-open") { const t = Number(v); this._set({ akOpen: this._s.akOpen === t ? null : t }); }
    else if (act === "ak-all") this._set({ akAll: !this._s.akAll });
    else if (act === "ak-dot") {
      const t = Number(v), today = this._todaySteps(this._data?.ask?.adaptive || {}).reverse();
      const far = today.findIndex((x) => x.t === t) >= SHOWN;
      this._set({ akOpen: t, akAll: this._s.akAll || far });
      this._root.getElementById?.(`akstep-${Math.round(t)}`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
    else if (act === "loop") { const [n, mode] = v.split(":"); this._ws({ type: "underfloor_heating/loop/set", n: Number(n), mode }); }
    else if (act === "all-auto") this._ws({ type: "underfloor_heating/loops/auto" });
    else if (act === "pump-on") this._ws({ type: "underfloor_heating/pump/power_on" });
    else if (act === "goto") this._set({ tab: v, setup: null });
    else if (act === "link") this._ws({ type: "underfloor_heating/link", domain: v }).then(() => this._render());
    else if (act === "unlink") this._ws({ type: "underfloor_heating/unlink", domain: v }).then(() => this._render());
    else if (act === "all-log") this._set({ allLog: !this._s.allLog });
    else if (act === "fb-open") this._set({ fbOpen: { ...(this._s.fbOpen || {}), [v]: !this._s.fbOpen?.[v] } });
    else if (act === "why") this._set({ why: this._s.why === Number(v) ? null : Number(v) });
    else if (act === "setup-open") { e.preventDefault(); this._draft = this._settings ? JSON.parse(JSON.stringify(this._settings)) : null; this._s.setup = null; this._s.guide = null; this._goStep(this._nextStep()); }
    else if (act === "setup-exit") { e.preventDefault(); this._ws({ type: "underfloor_heating/setup/restore" }); this._set({ setup: null }); }
    else this._clickMore(act, v, el);
  }


  // ---- settings kit: save bar, steppers, field errors, tab in the address ----------------------

  _dirty() {
    return this._draft && this._settings ? countDiff(this._draft, this._settings) : 0;
  }

  _saveBar() {
    const n = this._dirty();
    const fe = this._fieldErr;
    const saved = this._savedAt && Date.now() - this._savedAt < 3000 && !n;
    const state = fe ? `<button type="button" class="save-state bad" id="save-state" data-act="goto-err">1 problem — ${esc(fe.msg)}</button>`
      : `<span class="save-state${n ? " dirty" : saved ? " ok" : ""}" id="save-state">${n ? `${n} unsaved change${n === 1 ? "" : "s"}` : saved ? "✓ Saved" : "No unsaved changes"}</span>`;
    const off = n ? "" : " disabled";
    // On a phone the bar sits at the bottom of the screen and is there only when it has something
    // to say: a change, a fresh ✓ or a problem. On a desk it stays in the header as it always was.
    const idle = !n && !saved && !fe;
    // The page keeps room under its last row while the bar is up; _render reads this for .bp.
    this._saveRoom = !idle;
    return `<div class="save-bar${idle ? " idle" : ""}">${state}<button class="btn quiet" id="revert-btn" data-act="revert"${off}>Revert</button><button class="btn primary" id="save-btn" data-act="save"${off}>Save</button></div>`;
  }

  _refreshSaveBar() {
    // While typing: patch the count and the buttons only, so the focused field is left alone.
    const st = this._root.getElementById("save-state");
    if (!st || this._fieldErr) return;
    const n = this._dirty();
    st.textContent = n ? `${n} unsaved change${n === 1 ? "" : "s"}` : "No unsaved changes";
    st.className = "save-state" + (n ? " dirty" : "");
    for (const id of ["revert-btn", "save-btn"]) { const b = this._root.getElementById(id); if (b) b.disabled = !n; }
    // Typing a change brings the phone's bottom bar up, and typing it back out puts the bar away:
    // this path never re-renders, so the bar would otherwise stay as the last render left it.
    st.closest(".save-bar")?.classList.toggle("idle", !n);
    st.closest(".bp")?.classList.toggle("save-room", !!n);
  }

  _fieldErrFor(field) {
    return this._fieldErr && this._fieldErr.field === field ? this._fieldErr.msg : "";
  }

  _gotoErr() {
    const fe = this._fieldErr;
    if (!fe) return;
    const el = this._root.querySelector(`[data-field="${CSS.escape(fe.field)}"]`);
    (el?.closest(".field, .row, td, div") || this._root.querySelector(".notice.error"))?.scrollIntoView({ block: "center", behavior: "smooth" });
    if (el) setTimeout(() => el.focus({ preventScroll: true }), 300);
  }

  _checkLimits() {
    // The page knows each field's limits; refuse before asking the server, at the field.
    for (const el of this._root.querySelectorAll("input[data-field]")) {
      const raw = el.value.trim();
      if (raw === "" && el.dataset.nullable) continue;
      const v = Number(raw), min = el.getAttribute("min"), max = el.getAttribute("max");
      const label = el.getAttribute("aria-label") || "This value";
      if (raw === "" || !Number.isFinite(v)) {
        if (el.getAttribute("inputmode") === "decimal" || el.type === "number") return { field: el.dataset.field, msg: `${label}: enter a number` };
        continue;
      }
      if ((min !== null && v < Number(min)) || (max !== null && v > Number(max))) {
        return { field: el.dataset.field, msg: `${label}: ${min !== null && max !== null ? `${min}–${max}` : min !== null ? `at least ${min}` : `at most ${max}`}` };
      }
    }
    return null;
  }

  _refused(err) {
    const code = errCode(err);
    if (code.startsWith("invalid:")) {
      this._fieldErr = { field: code.slice(8), msg: errText(err) };
      this._error = null;
      this._openFieldFor?.(this._fieldErr.field);
    } else {
      this._error = errText(err);
    }
    this._render();
    requestAnimationFrame(() => this._gotoErr());
  }

  _stepBy(btn, dir) {
    const input = btn.parentElement.querySelector("input");
    if (!input || input.disabled) return;
    const step = Number(input.getAttribute("step")) || 1;
    const min = input.getAttribute("min"), max = input.getAttribute("max");
    const cur = input.value.trim() === "" ? (min !== null ? Number(min) : 0) : Number(input.value);
    if (!Number.isFinite(cur)) return;
    const dec = (String(step).split(".")[1] || "").length;
    let v = Math.round((cur + dir * step) / step) * step;
    if (min !== null) v = Math.max(v, Number(min));
    if (max !== null) v = Math.min(v, Number(max));
    input.value = v.toFixed(dec);
    this._input({ target: input, type: "change" });
  }

  _holdStart(e) {
    const btn = e.target.closest(".sb");
    if (!btn || btn.disabled) return;
    e.preventDefault();
    const dir = Number(btn.dataset.sb);
    this._holdStop();
    this._stepBy(btn, dir);
    this._hold = setTimeout(() => { this._hold = setInterval(() => {
      const again = this._root.contains(btn) ? btn : null;
      if (!again || again.disabled) return this._holdStop();
      this._stepBy(again, dir);
    }, 90); }, 450);
  }

  _holdStop() {
    if (this._hold) { clearTimeout(this._hold); clearInterval(this._hold); this._hold = null; }
  }

  // ---- shared pieces --------------------------------------------------

  _info(id, label, explain, right = false) {
    const open = this._s.openInfo === id;
    return `<span class="info-wrap"><button class="info" data-act="info" data-v="${esc(id)}" aria-label="Explain ${esc(label)}">i</button>${
      open ? `<div class="dd-scrim" data-act="close"></div><div class="info-pop${right ? " r" : ""}" role="dialog"><b>${esc(label)}</b>${esc(explain)}</div>` : ""}</span>`;
  }

  _notLinked(text, domain) {
    return `<div class="notlinked"><div class="spacer">${esc(text)}</div><button class="btn sm" data-act="link" data-v="${domain}">Link</button></div>`;
  }

  _linked(domain) {
    return Boolean(this._data?.links?.[domain]);
  }

  _cfgRooms() {
    if (!this._areaMode() || !this._settings) return this._settings?.rooms || {};
    return this._roomView(this._settings).rooms;
  }

  // ---- render ---------------------------------------------------------

  _render() {
    const tab = this._s.tab;
    this._lk.watch(tab === "Settings" && !this._s.setup && !!this._hass);
    const body = !this._data && !this._error
      ? `<main><div class="empty">Connecting to the manifold…</div></main>`
      : this._s.setup ? this._setupPage()
        : tab === "Now" ? this._now() : tab === "History" ? this._historyTab() : this._settingsTab();
    // The header and the tabs travel together, so on a phone they can stay at the top as one. The
    // header is drawn first: its save bar says whether the page needs room for it at the bottom.
    this._saveRoom = false;
    const chrome = `<div class="chrome">${this._appbar()}${this._s.setup ? "" : this._tabs()}</div>`;
    const html = `<style>${STYLES}${CK_STYLES}${PK_STYLES}${LK_STYLES}</style><div class="bp${this._saveRoom ? " save-room" : ""}">${chrome}${
      this._error ? `<div class="notice error" role="alert">${esc(this._error)}</div>` : ""}${body}</div>`;
    if (html === this._html) return;
    this._html = html;
    if (!this._root.firstChild) {
      this._root.innerHTML = html;
    } else {
      // Patch in place: only what changed is touched, so the page never jumps to
      // the top and no control is swapped under a finger mid-tap.
      const next = document.createElement("template");
      next.innerHTML = html;
      morphChildren(this._root, next.content);
    }
    this._placePopovers();
  }

  _placePopovers() {
    // An (i) bubble is nudged sideways until it sits wholly on the screen, 8 px from either edge.
    const vw = window.innerWidth || document.documentElement.clientWidth;
    for (const pop of this._root.querySelectorAll(".info-pop")) {
      pop.classList.remove("r");
      pop.style.transform = "";
      const box = pop.getBoundingClientRect();
      const shift = box.right > vw - 8 ? vw - 8 - box.right : 0;
      const left = box.left + shift;
      const fix = left < 8 ? shift + (8 - left) : shift;
      if (fix) pop.style.transform = `translateX(${Math.round(fix)}px)`;
    }
    // A dropdown menu, too, is nudged until it sits wholly on the screen.
    for (const menu of this._root.querySelectorAll(".dd-menu")) {
      menu.style.maxWidth = `${vw - 16}px`;
      menu.style.transform = "";
      const box = menu.getBoundingClientRect();
      const shift = box.right > vw - 8 ? vw - 8 - box.right : box.left < 8 ? 8 - box.left : 0;
      if (shift) menu.style.transform = `translateX(${Math.round(shift)}px)`;
    }
    this._pk.place(this._root);
  }

  _appbar() {
    const status = this._data?.status || "Idle";
    const label = { Guard: "Guard", Summer: "Summer", Heating: "Heating", Idle: "Idle" }[status] || status;
    // A guide and setup are pages under the module: on a phone ‹ takes the place of ☰, and the
    // module's name sits over the page's as an overline. Close and Finish later do what ‹ does,
    // so a phone, with room for one line, keeps only ‹.
    const back = (act) => `<button type="button" class="bar-icon" data-act="${act}" aria-label="Back to Underfloor heating">${BAR_ICONS.back}</button>`;
    if (this._s.setup && this._s.guide) {
      return `<div class="appbar">${back("guide-done")}<button class="back" data-act="guide-done" aria-label="Back to Underfloor heating">‹</button><div class="crumb"><a href="#" data-act="guide-done">Underfloor heating</a><span class="sep">/</span><div class="appname">Calibrate flow</div></div><span class="spacer"></span>
        <button class="btn quiet hide-sm" data-act="guide-done">Close</button></div>`;
    }
    if (this._s.setup) {
      return `<div class="appbar">${back("setup-exit")}<button class="back" data-act="setup-exit" aria-label="Back to Underfloor heating">‹</button><div class="crumb"><a href="#" data-act="setup-exit">Underfloor heating</a><span class="sep">/</span><div class="appname">Set up</div></div><span class="spacer"></span>
        <span class="small hide-sm">Step ${this._s.setup} of 4</span><button class="btn quiet hide-sm" data-act="setup-exit">Finish later</button></div>`;
    }
    // Set up is the bar's one icon on a phone; on a desk it keeps its words.
    const setupLabel = this._finished().size ? "Continue setup" : "Set up";
    const right = this._s.tab === "Settings"
      ? this._saveBar()
      : `<span class="small hide-sm">Manifold · ${this._data?.loops?.length || 6} loops</span>${this._data && !this._setupComplete() ? `<button class="btn bar-action" data-act="setup-open" aria-label="${setupLabel}">${BAR_ICONS.setup}<span class="bar-label">${setupLabel}</span></button>` : ""}`;
    // ☰ shows only on a phone, where Home Assistant hides its own header and this is the way to its menu.
    return `<div class="appbar"><button type="button" class="bar-icon" data-act="ha-menu" aria-label="Open Home Assistant menu">${BAR_ICONS.menu}</button><span class="mark"></span><div class="appname">Underfloor heating</div><span class="${STATUS_PILL[status] || "status offline"}">${esc(label)}</span><span class="spacer"></span>${right}</div>`;
  }

  _tabs() {
    return `<div class="tabs" role="tablist">${["Now", "History", "Settings"].map((t) =>
      `<button class="${t === this._s.tab ? "active" : ""}" role="tab" data-act="tab" data-v="${t}">${t}</button>`).join("")}</div>`;
  }

  // ---- Now ------------------------------------------------------------

  _problemAction(p) {
    if (p.key === "manual_hold") return `<button class="btn sm" data-act="all-auto">Set all to Auto</button>`;
    if (p.key === "pump_power_on") return `<button class="btn sm" data-act="pump-on">Set to on</button>`;
    if (p.key === "calibration") return `<button class="btn sm quiet" data-act="guide" data-v="cal">Calibrate</button>`;
    if (p.key === "standby_loop") return `<button class="btn sm quiet" data-act="goto" data-v="Settings">Settings</button>`;
    return "";
  }

  _loopControl(l) {
    const cur = l.controllable ? (l.hold == null ? "auto" : l.hold ? "open" : "closed") : (l.hold ?? l.wanted) ? "open" : "closed";
    const opts = l.controllable ? [["auto", "Auto"], ["open", "Open"], ["closed", "Closed"]] : [["open", "Open"], ["closed", "Closed"]];
    return `<div class="seg" role="group" aria-label="${esc(fullName(l))}">${opts.map(([k, label]) =>
      `<button class="${k === cur ? "on" : ""}" aria-pressed="${k === cur}" data-act="loop" data-v="${l.n}:${k}">${label}</button>`).join("")}</div>`;
  }

  _roomCell(room) {
    if (!room) return "";
    const t = room.temperature != null ? `${f1(room.temperature)}°` : "—";
    return `${t} <span class="small">${room.target != null ? "→ " + room.target + "°" : ""}</span>`;
  }

  _loopRow(l, extra = {}) {
    const [pill, pillCls] = VALVE_PILL[l.valve] || VALVE_PILL.unknown;
    const isOpen = l.valve === "open" || l.valve === "opening";
    const cls = "lrow" + (extra.member ? " member" : "") + (isOpen ? " isopen" : "") + (l.valve === "unknown" ? " unknown" : "") + (l.rule === "window" ? " paused" : "");
    const share = l.share != null && isOpen ? l.share : null;
    const room = extra.room === undefined ? (l.rooms.length === 1 ? l.rooms[0] : null) : extra.room;
    const tag = extra.role ? `<span class="role${extra.role === "leading" ? " lead" : ""}">${extra.role}</span>` : extra.tag ? `<span class="tag">${esc(extra.tag)}</span>` : "";
    const metaBits = [l.flow != null ? `${f1(l.flow)} l/min · ${share ?? 0} % of the flow` : this._data?.calibrated ? "no flow" : "not calibrated"];
    if (room) metaBits.push(`room ${room.temperature != null ? f1(room.temperature) + "°" : "—"}${room.target != null ? " → " + room.target + "°" : ""}`);
    const why = (l.checks || []).length > 0;
    const shown = why && this._s.why === l.n;
    const nameAttrs = why ? ` why" data-act="why" data-v="${l.n}" role="button" tabindex="0" aria-expanded="${shown}" title="Why it is ${l.wanted ? "open" : "closed"}` : "";
    return `<div class="${cls}"><span class="idx">${l.n}</span>
      <div class="lname${nameAttrs}"><div class="nm${l.rooms.length ? "" : " unmapped"}">${esc(fullName(l))}${tag}</div><div class="small">${esc(extra.sub ?? l.reason ?? "")}</div><div class="small lmeta">${esc(metaBits.join(" · "))}</div></div>
      <span><span class="${pillCls}">${pill}</span></span>
      <span class="num">${l.flow != null ? f1(l.flow) + '<span class="small"> l/min</span>' : "—"}</span>
      <span class="num">${share != null ? share + " %" : "—"}<div class="share"><div style="width:${share || 0}%"></div></div></span>
      <span class="rt">${room ? this._roomCell(room) : ""}</span>
      <span class="act">${this._loopControl(l)}</span></div>${shown ? this._loopWhy(l) : ""}`;
  }

  /** A loop's checks, in the order they ran; the one that decided is marked. */
  _loopWhy(l) {
    const word = l.wanted ? "open" : "closed";
    const rows = l.checks.map((c) => `<div class="wck ${c.state}"><span class="k">${esc(c.label)}${c.state === "decides" ? '<span class="tag">Decides</span>' : ""}</span><span class="v">${esc(c.text)}</span></div>`).join("");
    const until = l.until ? ` until ${hhmm(l.until)}` : "";
    const after = l.until && l.rule === "room" ? `<span class="small">then it ${l.wanted ? "may close" : "opens"} by itself if the room still ${l.wanted ? "doesn't need" : "wants"} heat</span>` : "";
    return `<div class="lwhy" aria-label="Why ${esc(fullName(l))} is ${word}"><div class="lh">Why it is ${word} · checked in this order</div>${rows}<div class="res">${word[0].toUpperCase() + word.slice(1)}${until}${after}</div></div>`;
  }

  /** After the owner's change moved a loop past its minimum time: a line saying so, for a while. */
  _appliedLine(order) {
    const a = this._data?.applied, s = this._settings?.settings;
    if (!a || !s || Date.now() / 1000 - a.at > 900) return "";
    const ns = order.filter((n) => a.loops[String(n)] !== undefined);
    if (!ns.length) return "";
    const loops = this._data.loops;
    const name = (n) => { const l = loops.find((x) => x.n === n); return l ? fullName(l) : `Loop ${n}`; };
    const head = ns.map((n) => `${esc(name(n))} ${a.loops[String(n)] ? "opened" : "closed"}`).join(", ");
    const n0 = ns[0], opened = a.loops[String(n0)], was = a.was?.[String(n0)];
    const hold = opened ? s.min_closed_s : s.min_open_s;
    const setting = `A loop stays ${opened ? "closed" : "open"} at least`;
    const sub = was != null ? `It had ${opened ? "closed" : "opened"} at ${hhmm(was)}. A change you make skips <b>${setting}</b>, so it didn't wait until ${hhmm(was + hold)}.`
      : `A change you make skips <b>${setting}</b>.`;
    return `<div class="applied" role="status"><span class="dot"></span><div class="grow"><div><b>Applied now.</b> ${head} at ${hhmm(a.at)}.</div><div class="sub">${sub}</div></div></div>`;
  }

  _loopsTable() {
    const d = this._data;
    const rooms = this._cfgRooms();
    const byN = Object.fromEntries(d.loops.map((l) => [l.n, l]));
    const done = new Set();
    const rows = [];
    for (const l of d.loops) {
      if (done.has(l.n)) continue;
      const room = l.rooms.length === 1 ? rooms[l.rooms[0].id] : null;
      if (room && room.order.length > 1) {
        const members = room.order.map((n) => byN[n]).filter(Boolean);
        members.forEach((m) => done.add(m.n));
        const open = members.filter((m) => m.valve === "open" || m.valve === "opening");
        const flows = open.map((m) => m.flow).filter((f) => f != null);
        const flow = flows.length ? flows.reduce((a, f) => a + f, 0) : null;
        const share = open.reduce((a, m) => a + (m.share ?? 0), 0);
        const ns = members.map((m) => m.n);
        rows.push(`<div class="lrow lgroup${open.length ? " isopen" : ""}"><span class="idx">${Math.min(...ns)}–${Math.max(...ns)}</span>
          <div class="lname"><div class="nm">${esc(room.name)}</div><div class="small lmeta">${flow != null ? f1(flow) + " l/min · " + share + " % of the flow · " : ""}room ${l.rooms[0].temperature != null ? f1(l.rooms[0].temperature) + "°" : "—"}${l.rooms[0].target != null ? " → " + l.rooms[0].target + "°" : ""}</div><div class="small">up to ${room.most_open} ${room.most_open === 1 ? "loop" : "loops"} at once · order ${room.order.join(" → ")}</div></div>
          <span><span class="${open.length ? "status open" : "status offline"}">${open.length} of ${members.length} open</span></span>
          <span class="num">${flow != null ? f1(flow) + '<span class="small"> l/min</span>' : "—"}</span>
          <span class="num">${open.length && share ? share + " %" : "—"}<div class="share"><div style="width:${share || 0}%"></div></div></span>
          <span class="rt">${this._roomCell(l.rooms[0])}</span><span class="act"></span></div>`);
        members.forEach((m, i) => rows.push(this._loopRow(m, { member: true, room: null, role: m.controllable ? (i < room.most_open ? "leading" : "standby") : null })));
        continue;
      }
      done.add(l.n);
      const shared = l.rooms.length > 1;
      const sh = d.shared?.[String(l.n)];
      rows.push(this._loopRow(l, shared ? { tag: "Shared", sub: sh && l.controllable ? sh.why : l.reason, room: null } : {}));
    }
    return rows.join("");
  }

  _now() {
    const d = this._data;
    const m = d.manifold, p = d.pump;
    const sections = [];
    const guardCls = d.guard.state === "ok" ? "cell" : "cell warn";
    const supplyNote = d.guard.state === "cut" ? `above the ${m.cut} °C cut-off · every loop closed`
      : d.guard.state === "warn" ? `above the ${m.warn} °C warning · loops close at ${m.cut}`
        : `after the mixing valve · guard ${m.warn} / ${m.cut} °C`;
    const guardInfo = this._info("guard", "Supply guard", `The mixing valve should keep floor water at ${m.mixing} °C. If it sticks, hot boiler water could reach the floor. Above ${m.warn} °C you get a warning; above ${m.cut} °C every loop closes until the supply cools again. It protects the floor covering; it does not replace the mixing valve.`);
    const openLoops = d.loops.filter((l) => l.valve === "open" || l.valve === "opening");
    const totalFlow = openLoops.reduce((a, l) => a + (l.flow ?? 0), 0);
    const heat = m.heat_kw == null ? "—" : `≈ ${f1(m.heat_kw)}`;
    const heatNote = !this._data?.calibrated ? "Calibrate flow to see it"
      : openLoops.length ? `≈ estimate · ${f1(totalFlow)} l/min × Δ ${f1(m.delta)} °C` : "no loop open";
    const pumpState = !p.plug ? "Not controlled" : p.on ? "On" : "Off";
    const pumpNote = !p.plug ? "Choose the pump's plug in Settings → Hardware" : `speed ${p.speed} · starts ${dur(p.start_s)} after the first valve opens`;
    if (d.problems.length) {
      sections.push(`<section><div class="sl">Problems <span class="est">· ${d.problems.length} open · each is also a problem sensor in Home Assistant</span></div><div class="band">${d.problems.map((x) =>
        `<div class="drow"><span class="${SEV[x.severity][0]}">${SEV[x.severity][1]}</span><div class="grow"><div>${esc(x.title)}</div><div class="sub">${esc(x.detail)}</div></div>${this._problemAction(x)}</div>`).join("")}</div></section>`);
    }


    sections.push(`<section><div class="sl">Manifold now</div><div class="grid g4">
      <div class="${guardCls}"><span class="lbl codeline">Supply${guardInfo}</span><span class="read">${f1(m.supply)}<span class="unit">°C</span></span><span class="small">${esc(supplyNote)}</span></div>
      <div class="cell"><span class="lbl">Return</span><span class="read">${f1(m.return)}<span class="unit">°C</span></span><span class="small">${m.delta != null ? `Δ ${f1(m.delta)} °C across the floor` : ""}</span></div>
      <div class="cell"><span class="lbl">Heat output</span><span class="read">${heat}<span class="unit">kW</span></span><span class="small">${esc(heatNote)}</span>${openLoops.length && m.delta != null ? `<span class="small">${this._deltaReading(m.delta)}</span>` : ""}</div>
      <div class="cell"><span class="lbl">Manifold pump</span><span class="read">${pumpState}</span><span class="small">${esc(pumpNote)}</span></div></div></section>`);

    sections.push(this._askCard(d));

    const manual = d.loops.filter((l) => !l.controllable);
    const manualNote = !manual.length ? "" : !this._linked("room_thermostat")
      ? `<b>Manual loops.</b> Room Thermostat is not linked, so loops open and close only when you set them here. Set each one with Open / Closed; it stays that way, also after a restart. The supply guard still closes every loop above ${m.cut} °C. `
      : `<b>Manual loops.</b> ${manual.map((l) => fullName(l)).join(", ")} ${manual.length === 1 ? "is" : "are"} not controlled by a room yet. Set each one with Open / Closed; it stays that way, also after a restart. `;
    const typeInfo = this._info("type", "Normally open or normally closed", "A normally open (NO) actuator lets water through when it has no power and needs power to close. A normally closed (NC) one is the reverse. After a power cut every normally open loop opens, which is safe because the mixing valve still limits the water. The page always shows the valve, not the relay.", true);
    sections.push(`<section><div class="sl">Loops <span class="est">— ${openLoops.length} of ${d.loops.length} open</span></div><div class="band">
      <div class="lhead"><span>#</span><span>Heats</span><span>Valve</span><span class="num">Flow</span><span class="num">Share ≈</span><span class="rt">Room → target</span><span></span></div>
      ${this._loopsTable()}
      <div class="loopnote">${manualNote}Valve states are what the valve board reports, not the relays. Opening and closing take about ${dur(d.settings.actuator_s)}, so those times are estimates. If Zigbee drops, the board keeps every valve where it is and the state shows Unknown; Home Assistant sends each loop's wanted state again when it reconnects.${typeInfo}</div></div></section>`);

    const b = d.boiler;
    const boiler = b.linked
      ? `<div class="grid g3"><div class="cell"><span class="lbl">Boiler flow</span><span class="read">${f1(b.flow)}<span class="unit">°C</span></span><span class="small">${m.supply != null ? `the mixing valve takes it down to the floor water, ${f1(m.supply)} °C now` : "the mixing valve takes it down to the floor water"}</span></div>
          <div class="cell"><span class="lbl">Flame</span><span class="read">${b.flame == null ? "—" : b.flame ? "On" : "Off"}</span></div>
          <div class="cell"><span class="lbl">State</span><span class="read">${esc(b.status || "—")}</span><span class="small">${esc(b.status_label || "")}</span></div></div>`
      : this._notLinked("Link Boiler to see the water arriving at the manifold, and to let open loops ask it for warm enough water.", "ebus_boiler");
    sections.push(`<section><div class="sl">From Boiler</div>${boiler}</section>`);
    return `<main>${sections.join("")}</main>`;
  }

  // ---- Boiler temperature for the floor -----------------------------------
  // Adaptive (asking.py): watches the floor water after the mixing valve and asks the boiler for
  // the least that keeps it where it is wanted; every step is listed with its reason. Or Fixed.

  _deltaReading(dt) {
    const k = dt > 8 ? "The floor is cold and soaking up heat." : dt < 2 ? "Under 2: the floor is full, or the rooms are at target." : "Normal: 3–7 °C apart.";
    const c = dt >= 2 && dt <= 8 ? ' style="color:var(--ok)"' : "";
    return `<span${c}>${esc(k)}</span>${dt >= 2 && dt <= 8 ? " Over 8, the floor is cold and soaking up heat; under 2, it is full or the rooms are at target." : ""}`;
  }

  _askState(a, d) {
    const ad = a.adaptive, nx = ad.next_at, step = ad.step;
    const lo = +(ad.want - ad.close).toFixed(2), hi = +(ad.want + ad.close).toFixed(2);
    const w = ad.last != null ? `${f1(ad.last)} °C` : null;
    const flow = ad.flow;
    const downs = ad.down_checks > 1 ? `${ad.down_checks} checks in a row` : "a check";
    switch (ad.phase) {
      case "idle": return ["Nothing asked", `No loop is open. When one opens, it starts at ${a.flow} °C.`, "Idle", "status offline"];
      case "settling": return ["Started", `Asking ${flow} °C${nx ? `. Next check at ${hhmm(nx)}` : ""}: it steps up if the floor water is below ${lo}, and down after ${downs} above ${hi}.`, "Starting", "status waiting"];
      case "rising": return ["Stepping up", `Floor water ${w}, below ${lo}: asked ${step} °C more.${nx ? ` <span class="mut">Next check at ${hhmm(nx)}: another step if it is still short.</span>` : ""}`, "Rising", "status waiting"];
      case "ceiling": return ["At the most it may ask", `Floor water ${w}, below ${lo}, but ${flow} °C is the most it may ask. If it stays short for an hour, turn the mixing-valve knob up a little.`, "Ceiling", "status warn"];
      case "knob": return ["Turn the valve knob up", `Floor water ${w}, below ${lo} for an hour at ${flow} °C, the most it may ask. More from the boiler won't help now: turn the knob of the mixing valve up a little.`, "Valve knob", "status warn"];
      case "lowest": return ["At the least it may ask", `Floor water ${w}, above ${hi}, but ${flow} °C is the least it may ask. Lower Never ask less than in Settings, or the mixing valve.`, "Lowest", "status warn"];
      default:
        return ["Holding", `Holding ${flow} °C: the floor water is where you want it, so ${flow} °C is remembered for this many open loops.${ad.above ? ` <span class="mut">Above ${hi} at ${ad.above} of ${ad.down_checks} checks: ${ad.down_checks - ad.above === 1 ? "one more" : `${ad.down_checks - ad.above} more`} and it steps down.</span>` : ""}`, "Holding", "status online"];
    }
  }

  /** Today's Adaptive steps, oldest first, each with the value before it. */
  _todaySteps(ad) {
    const day0 = new Date(); day0.setHours(0, 0, 0, 0);
    const all = ad.steps || [];
    return all.map((x, i) => ({ ...x, prev: i ? all[i - 1].flow : null })).filter((x) => x.t * 1000 >= day0.getTime());
  }

  /** What a step did, and its colour: up (orange), down (ink), holding (green), remembered (blue). */
  _stepLook(x) {
    const dv = x.prev != null ? x.flow - x.prev : 0;
    const sign = dv > 0 ? `+${dv}` : `−${-dv}`;
    return x.kind === "start" ? [`${x.flow} °C`, ""]
      : x.kind === "remembered" ? [`→ ${x.flow} °C`, "mem"]
        : x.kind === "hold" ? [`holding ${x.flow} °C`, "ok"]
          : ["ceiling", "lowest", "knob"].includes(x.kind) ? [`at ${x.flow} °C`, "warn"]
            : dv ? [`${sign} → ${x.flow} °C`, dv > 0 ? "up" : ""] : [`${x.flow} °C`, ""];
  }

  /** The reason in a few words; the full sentence opens under the row. */
  _askShort(x, ad) {
    const lo = f1(ad.want - ad.close), hi = f1(ad.want + ad.close);
    const fw = /Floor water (-?[\d.]+) °C/.exec(x.why)?.[1];
    const open = /(\d+) open(?![a-z])/.exec(x.why)?.[1]; // "4 open", never the "3" of "Loops 1, 3 opened"
    const rows = /at (\d+) checks in a row/.exec(x.why)?.[1];
    switch (x.kind) {
      case "start": return x.why.startsWith("Restarted") ? "restarted" : "started";
      case "remembered": return open ? `${open} loops: remembered` : "remembered";
      case "hold": return fw ? `held ${fw}` : "holding";
      case "up": return fw ? `${fw} < ${lo}` : "stepped up";
      case "down": return fw ? `${fw} > ${hi}${rows ? `, ${rows} checks` : ""}` : "stepped down";
      case "ceiling": return fw ? `${fw} < ${lo}, at the most` : "at the most";
      case "knob": return "turn the valve knob up";
      case "lowest": return fw ? `${fw} > ${hi}, at the least` : "at the least";
      default: return x.why.split(":")[0];
    }
  }

  _askSteps(ad) {
    const today = this._todaySteps(ad).reverse();
    const all = !!this._s.akAll || today.length <= SHOWN;
    const shown = all ? today : today.slice(0, SHOWN);
    const head = `<div class="row akhead"><span class="lbl">Steps today</span>${today.length ? `<span class="aksum">${today.length <= SHOWN ? `${today.length} ${today.length === 1 ? "step" : "steps"}` : all ? `${today.length} steps` : `last ${SHOWN} of ${today.length}`}</span>` : ""}</div>`;
    if (!today.length) return `${head}<div class="row"><div class="grow small">No steps yet today.</div></div>`;
    const chev = `<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5 6 7.5 9 4.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"></path></svg>`;
    const rows = shown.map((x) => {
      const [v, c] = this._stepLook(x);
      const open = this._s.akOpen === x.t;
      return `<div class="akstep" id="akstep-${Math.round(x.t)}"><button type="button" class="akrow" data-act="ak-open" data-v="${x.t}" aria-expanded="${open}">
        <span class="tv"><span class="t">${hhmm(x.t)}</span><span class="v ${c}">${esc(v)}</span></span><span class="s">${esc(this._askShort(x, ad))}</span>${chev}</button>
        ${open ? `<div class="akwhy">${esc(x.why)}</div>` : ""}</div>`;
    }).join("");
    const more = today.length > SHOWN ? `<div class="akmore"><button type="button" data-act="ak-all">${all ? `Show the last ${SHOWN}` : `Show all ${today.length}`}</button></div>` : "";
    return head + rows + more;
  }

  /** Today's steps as dots on the Boiler asked line; a tap opens the step's row. */
  _askDots(ad, w, y, H) {
    if (!ad) return "";
    return this._todaySteps(ad).filter((x) => x.t >= w.t0 && x.t <= w.t1).map((x) => {
      const [v, c] = this._stepLook(x);
      const on = this._s.akOpen === x.t;
      return `<button type="button" class="akdot ${c}${on ? " on" : ""}" style="left:${(w.f(x.t) * 100).toFixed(2)}%;top:${((y(x.flow) / H) * 100).toFixed(2)}%" data-act="ak-dot" data-v="${x.t}" aria-label="${esc(`${hhmm(x.t)} ${v}: ${x.why}`)}"><i></i></button>`;
    }).join("");
  }

  _askCard(d) {
    const a = d.ask;
    const fixed = a.mode === "fixed";
    const title = `<div class="sl">Boiler temperature for the floor <span class="est">— ${fixed ? "Fixed" : "Adaptive"}</span></div>`;
    if (!d.boiler.linked) return `<section>${title}${this._notLinked("Link Boiler so open loops can ask it for warm enough water.", "ebus_boiler")}</section>`;
    const sup = d.manifold.supply;
    if (fixed) {
      const top = `<div class="aktop">
        <div class="akn"><span class="lbl">Asking the boiler</span><span class="big">${a.flow}<span class="unit">°C</span></span><span class="small">fixed, as set in Settings${d.floor_minimum.sent ? "" : " · not sent: no loop open"}</span></div>
        <div class="akn"><span class="lbl">Floor water</span><span class="big">${f1(sup)}<span class="unit">°C</span></span><span class="small">now</span></div>
        <div class="aktext"><div>Always ${a.flow} °C while a loop is open. Nothing adjusts it.</div><div class="small">The floor water is whatever the mixing valve makes from ${a.flow} °C. To have it kept at a temperature you choose, switch to Adaptive in Settings.</div></div></div>`;
      return `<section>${title}<div class="band">${top}${this._askChart(null)}</div></section>`;
    }
    const ad = a.adaptive;
    const lo = ad.want - ad.close, hi = ad.want + ad.close;
    const shown = ad.last != null ? ad.last : sup;
    const inBand = shown != null && shown >= lo && shown <= hi;
    const [, text, pill, cls] = this._askState(a, d);
    const s0 = ad.want - 3, s1 = ad.want + 2, pos = (v) => Math.max(0, Math.min(100, ((v - s0) / (s1 - s0)) * 100));
    const bar = `<div class="akbar" role="img" aria-label="Floor water ${shown != null ? f1(shown) : "unknown"} °C, wanted ${f1(lo)} to ${f1(hi)}"><span class="band" style="left:${pos(lo).toFixed(1)}%;width:${(pos(hi) - pos(lo)).toFixed(1)}%"></span>${shown != null ? `<span class="mark${inBand ? "" : " off"}" style="left:${pos(shown).toFixed(1)}%"></span>` : ""}</div>
      <div class="akscale"><span>${f1(s0)}</span><span>wanted ${f1(lo)}–${f1(hi)}</span><span>${f1(s1)}</span></div>`;
    const top = `<div class="aktop">
      <div class="akn"><span class="lbl">Asking the boiler</span><span class="big">${a.flow}<span class="unit">°C</span></span><span class="small">between ${ad.low} and ${ad.high}${d.floor_minimum.sent ? "" : " · not sent: no loop open"}</span></div>
      <div class="akn"><span class="lbl">Floor water</span><span class="big${shown == null ? "" : inBand ? " ok" : " off"}">${f1(shown)}<span class="unit">°C</span></span><span class="small">wanted ${+ad.want} ± ${ad.close} · ${ad.last != null ? `last ${Math.round(ad.check_s / 60)} min` : "now"}</span></div>
      <div class="aktext">${bar}<div class="aknow"><span class="${cls}">${pill}</span> ${text}</div>${ad.hot_water ? `<div class="small">Hot water for the taps now: the floor water dips, so these minutes are not counted.</div>` : ""}</div></div>`;
    return `<section>${title}<div class="band">${top}${this._askChart(ad)}
      ${this._askSteps(ad)}</div></section>`;
  }

  _askChart(ad) {
    const sel = this._sel("ax");
    const controls = this._pk.bar("ax", this._pkCfg("ax"));
    const wait = (text) => `<div class="chart"><div class="ck-top"><span class="small"></span><div class="ck-ctl">${controls}</div></div><div class="empty">${esc(text)}</div></div>`;
    const msg = this._axMsg();
    if (!msg) return wait("Pick a first day on or before the last day.");
    const ans = this._need("ask", msg, this._rolls(sel));
    if (!ans) return wait("Loading the chart…");
    if (ans.error) return wait(ans.error);
    const hc = ans.data;
    const P = UnderfloorHeatingPage;
    const cur = P._dense(hc, ["sup", "ret", "ask"]);
    const c = sel.cmp.kind !== "none" && hc.compare ? hc.compare : null;
    const shift = c ? hc.start - c.start : 0;
    const was = c ? P._dense(c, ["sup", "ret", "ask"], shift) : null;
    const half = cur.S / 2;
    const val = (pts, t) => ChartKit.at(pts, t, half * 1.01)?.[1] ?? null;
    const T = (x) => (typeof x === "number" ? `${f1(x)} °C` : "—");
    const A = (x) => (typeof x === "number" ? `${Math.round(x)} °C` : "—");
    const H = 180;
    const colour = { sup: "var(--c-flow)", ret: "var(--c-return)", ask: "var(--c-set)" };
    return this._ck.html("ask", {
      start: hc.start, end: hc.end, min: Math.min(3600, hc.end - hc.start), controls,
      summary: (w) => {
        const asks = ChartKit.seen(cur.pts.ask, w), sups = ChartKit.seen(cur.pts.sup, w);
        if (!asks.length && !sups.length) return "No readings recorded here yet.";
        const rng = (xs, dp) => (xs.length ? `${Math.min(...xs).toFixed(dp)}–${Math.max(...xs).toFixed(dp)}` : "—");
        return `Boiler asked ${rng(asks, 0)} °C · floor water ${rng(sups, 1)} °C`;
      },
      latest: " · latest",
      readout: (t, w) => {
        const at = (ChartKit.at(cur.pts.sup, t) || [t])[0];
        const vals = [];
        const one = (k, label, fmt, swc, sw) => {
          if (w.hidden.has(k)) return;
          vals.push({ k: label, v: fmt(val(cur.pts[k], at)), was: was ? fmt(val(was.pts[k], at)).replace(" °C", "") : null, swc, sw });
        };
        one("ask", "Boiler asked", A, "sw dash", "");
        one("sup", "Supply", T, "sw", `background:${colour.sup}`);
        one("ret", "Return", T, "sw", `background:${colour.ret}`);
        if (ad && !w.hidden.has("want")) vals.push({ k: "wanted", v: `${f1(ad.want - ad.close)}–${f1(ad.want + ad.close)} °C`, was: null, swc: "sw", sw: "background:var(--ok);opacity:.45" });
        return { t: at, time: P._when(at - half), vals, tail: was ? `was = ${P._when(at - half - shift)}` : "" };
      },
      snapLabel: (t) => P._when(t),
      panels: (w) => {
        const keys = ["ask", "ret", "sup"].filter((k) => !w.hidden.has(k));
        const values = keys.flatMap((k) => [...ChartKit.seen(cur.pts[k], w), ...(was ? ChartKit.seen(was.pts[k], w) : [])]);
        const band = ad && !w.hidden.has("want");
        const sc = P._tScale(band && values.length ? [...values, ad.want - ad.close, ad.want + ad.close] : values, H);
        const wantRect = band && values.length ? (() => { const y0 = sc.y(ad.want + ad.close), y1 = sc.y(ad.want - ad.close); return `<rect x="0" y="${y0.toFixed(1)}" width="1000" height="${Math.max(1, y1 - y0).toFixed(1)}" fill="var(--ok)" fill-opacity=".22"></rect>`; })() : "";
        const draw = (k, pts, faint) => {
          const d = k === "ask" ? P._stepPath(pts, w, sc.y, cur.S) : ChartKit.path(pts, w, sc.y);
          return `<path d="${d}" fill="none" stroke="${colour[k]}"${faint ? ' stroke-opacity=".35"' : ""} stroke-width="${faint ? 1.25 : k === "ask" ? 1.5 : 1.75}"${k === "ask" ? ' stroke-dasharray="5 4"' : ""} vector-effect="non-scaling-stroke"></path>`;
        };
        const faint = was ? keys.map((k) => draw(k, was.pts[k], true)).join("") : "";
        const lines = keys.map((k) => draw(k, cur.pts[k], false)).join("");
        const empty = values.length ? "" : `<div class="ck-empty">${keys.length ? "No readings recorded here yet." : "Every line is hidden. Turn one on below."}</div>`;
        return `<div class="ck-p" style="height:${H}px">${ChartKit.ylabs(sc.ticks, P._deg)}
          <svg viewBox="0 0 1000 ${H}" preserveAspectRatio="none" aria-hidden="true">${ChartKit.grid(sc.ticks)}${wantRect}${faint}${lines}</svg>${values.length && !w.hidden.has("ask") ? this._askDots(ad, w, sc.y, H) : ""}${empty}</div>`;
      },
      legend: [{ id: "sup", label: "Supply", swc: "sw", sw: `background:${colour.sup}` }, { id: "ret", label: "Return", swc: "sw", sw: `background:${colour.ret}` },
        { id: "ask", label: "Boiler asked", swc: "sw dash", sw: "" },
        ...(ad ? [{ id: "want", label: "Wanted", swc: "sw", sw: "background:var(--ok);opacity:.45" }] : [])],
      extras: was ? `<span class="small lgk">faint lines: ${esc(sel.cmp.label.toLowerCase())}</span>` : "",
    });
  }

  // ---- Ranges, comparisons and answers for every chart (0.4.4: each one is the Chart kit's) ------

  _tz() { return this._hass?.config?.time_zone; }

  _today() { return isoDayIn(new Date(), this._tz()); }

  /**
   * What each group of charts shows — History (hx) and the floor's request on Now (ax) — is the
   * Period picker kit's: a period and a comparison each, the comparison off until one is picked.
   */
  _pkCfg(which) {
    const common = { compare: ["previous", "lastyear", "custom", "none"], yearDays: 364,
      onChange: () => { for (const key of this._chartKeys(which)) this._ck.reset(key); this._render(); } };
    return which === "hx"
      ? { ...common, presets: ["h24", "today", "yesterday", "last7", "last30", "month", "lastmonth", "custom"], initial: "last7", first: this._hxFirst || null }
      : { ...common, presets: ["h6", "h24", "d3", "today", "yesterday", "custom"], initial: "h24" };
  }

  _sel(which) { return this._pk.sel(which, this._pkCfg(which)); }

  /** The period as the history and chart commands take it: a rolling span or hours, days, or moments. */
  _range(sel, rolling) {
    if (sel.rolling) return rolling;
    return sel.days ? { start: sel.days[0], end: sel.days[1] } : { start: sel.start, end: sel.end };
  }

  /** The comparison as they take it: previous, last year, the days picked, or the same hours on a day picked. */
  _cmpMsg(sel) {
    const c = sel.cmp;
    if (c.kind === "none") return null;
    if (c.kind === "previous") return { compare: "previous" };
    if (c.kind === "lastyear") return { compare: "last_year" };
    if (c.days) return { compare: "custom", compare_start: c.days[0], compare_end: c.days[1] };
    const day = isoDayIn(new Date((sel.end - c.shiftDays * 86400 - 1) * 1000), this._tz());
    return { compare: "custom", compare_start: day, compare_end: day };
  }

  /** History's two questions: the day figures and the manifold chart. */
  _hxMsgs() {
    const sel = this._sel("hx");
    const range = this._range(sel, { span: "24h" });
    const cmp = this._cmpMsg(sel);
    return { hist: { type: "underfloor_heating/history", ...range, ...(cmp || { compare: "none" }) },
      chart: { type: "underfloor_heating/chart", ...range, ...(cmp || {}) } };
  }

  _axMsg() {
    const sel = this._sel("ax");
    return { type: "underfloor_heating/ask/chart", ...this._range(sel, { hours: sel.hours }), ...(this._cmpMsg(sel) || {}) };
  }

  /** A range that runs up to now goes stale: it is asked again every 5 minutes, the old answer shown meanwhile. */
  _rolls(sel) { return sel.rolling || (!!sel.days && sel.days[1] >= this._today()); }

  /**
   * The answer to a question, asked once and kept under the question it answers, so an answer for a
   * range picked and picked back is never lost or mistaken for another's. Null until it comes.
   */
  _need(slot, msg, roll = false) {
    const key = JSON.stringify(msg);
    const box = ((this._asked ||= {})[slot] ||= { answers: new Map(), pending: new Set(), at: new Map() });
    const ans = box.answers.get(key) || null;
    const stale = ans && roll && Date.now() - (box.at.get(key) || 0) > 300000;
    if ((!ans || stale) && !box.pending.has(key) && this._hass) this._askWS(box, key, msg);
    return ans;
  }

  async _askWS(box, key, msg) {
    box.pending.add(key);
    try {
      const data = await this._hass.callWS(msg);
      box.answers.delete(key);
      box.answers.set(key, { data });
      if (this._error === LOST) this._error = null;
    } catch (err) {
      if (!box.answers.get(key)?.data) box.answers.set(key, { error: errText(err) });
      if (errText(err) === LOST) this._error = LOST;
    }
    box.at.set(key, Date.now());
    box.pending.delete(key);
    while (box.answers.size > 8) { const k = box.answers.keys().next().value; box.answers.delete(k); box.at.delete(k); }
    this._render();
  }

  _chartKeys(which) { return which === "hx" ? ["tl", "mani", "heat", "pumph"] : ["ask"]; }

  _ddPick(key, value) {
    if (key.startsWith("rm:") && this._draft) { this._ruleMode(key.slice(3), value); return; }
    if ((key.startsWith("rs:") || key.startsWith("rf:")) && this._draft) {
      const area = key.slice(3);
      this._touchArea(area);
      this._draft.area_rules ??= {};
      const was = this._draft.area_rules[area] || {};
      this._draft.area_rules[area] = key[1] === "s" ? { mode: "sensor", sensor: value, target: was.target ?? 21 } : { mode: "follow", follow_area: value };
      if (this._fieldErr?.field?.startsWith(`area_rules.${area}.`)) this._fieldErr = null;
    }
    this._render();
  }

  /** A custom dropdown, as Room Thermostat's. Options are [value, label]. */
  _dd(key, opts, value, { aria = "", right = false, disabled = false, placeholder = "—", mono = false, field = "" } = {}) {
    const open = this._s.openDd === key && !disabled;
    const cur = opts.find(([v]) => v === value);
    return `<div class="dd${open ? " open" : ""}${disabled ? " disabled" : ""}" data-act="noop"${field ? ` data-field="${esc(field)}"` : ""}><button type="button" class="dd-btn${mono ? " mono" : ""}" data-act="dd" data-v="${esc(key)}" aria-haspopup="listbox" aria-expanded="${open}" aria-label="${esc(aria)}"${disabled ? " disabled" : ""}>${esc(cur ? cur[1] : value ?? placeholder)}</button>${
      open ? `<div class="dd-scrim" data-act="dd-close"></div><div class="dd-menu${right ? " right" : ""}" role="listbox" data-act="noop">${opts.map(([v, label]) =>
        `<div class="dd-opt${v === value ? " on" : ""}" role="option" aria-selected="${v === value}" data-act="dd-pick" data-v="${esc(key)}|${esc(v)}">${esc(label)}</div>`).join("")}</div>` : ""}</div>`;
  }

  _hasPump() { return !!(this._settings?.settings?.pump_plug || this._data?.pump?.plug); }

  // ---- drawing helpers ---------------------------------------------------------------------------

  /**
   * A chart answer's points on its own buckets: [t, v] at each bucket's middle, null where nothing
   * was recorded. `shift` moves an earlier window's onto this one's. The pump as [from, to] runs.
   */
  static _dense(res, keys, shift = 0) {
    const S = Math.max(60, (res.step || 1) * 60);
    const n = Math.max(1, Math.ceil((res.end - res.start) / S - 1e-6));
    const vals = Object.fromEntries(keys.map((k) => [k, new Array(n).fill(null)]));
    const on = new Array(n).fill(false);
    for (const p of res.points || []) {
      const i = Math.min(n - 1, Math.max(0, Math.ceil((p.t - res.start) / S - 1e-6) - 1));
      for (const k of keys) if (typeof p[k] === "number") vals[k][i] = p[k];
      if (p.pump === true) on[i] = true;
    }
    const mid = (i) => Math.min(res.start + (i + 0.5) * S, res.end) + shift;
    const pts = Object.fromEntries(keys.map((k) => [k, vals[k].map((x, i) => [mid(i), x])]));
    const pump = [];
    let from = null;
    on.concat([false]).forEach((x, i) => {
      if (x && from == null) from = i;
      else if (!x && from != null) { pump.push([res.start + from * S + shift, Math.min(res.start + i * S, res.end) + shift]); from = null; }
    });
    return { S, n, pts, pump };
  }

  /** A held value (what the boiler was asked) as steps, inside the window. */
  static _stepPath(points, w, y, S) {
    const out = [];
    let prev = null;
    for (const [t, v] of points || []) {
      if (t < w.t0 - S || t > w.t1 + S) continue;
      if (v === null || v === undefined) { prev = null; continue; }
      const x = w.x(t).toFixed(1);
      out.push(prev == null ? `M${x} ${y(v).toFixed(1)}` : `L${x} ${y(prev).toFixed(1)} L${x} ${y(v).toFixed(1)}`);
      prev = v;
    }
    return out.join(" ");
  }

  /** A °C axis in 5° steps around the values in view. */
  static _tScale(values, height) {
    const seen = values.filter((x) => typeof x === "number" && Number.isFinite(x));
    const lo = seen.length ? Math.floor((Math.min(...seen) - 1) / 5) * 5 : 20;
    const hi = seen.length ? Math.max(lo + 5, Math.ceil((Math.max(...seen) + 1) / 5) * 5) : 40;
    return ChartKit.scale(lo, hi, height, hi - lo > 30 ? 10 : 5);
  }

  static _deg(v) { return `${v < 0 ? "−" : ""}${Math.abs(v)}°`; }

  /** "Thu 12 Nov · 22:00": a moment, as the readout row says it. */
  static _when(t) { return `${dayLabelY(new Date(t * 1000))} · ${hhmm(t)}`; }

  /** Runs as rects in a 12-high lane: all of it, or, when comparing, the top 8 for this period and a faint bottom 3 for the earlier one. */
  static _lane(spans, w, fill, part = "all") {
    const [y, h, op] = { all: [0, 12, ""], top: [0, 8, ""], was: [9, 3, ' fill-opacity=".55"'] }[part];
    return (spans || []).filter(([a, b]) => b > w.t0 && a < w.t1).map(([a, b]) => {
      const x0 = Math.max(0, w.x(a)), x1 = Math.min(1000, w.x(b));
      return `<rect x="${x0.toFixed(1)}" y="${y}" width="${Math.max(1, x1 - x0).toFixed(1)}" height="${h}" fill="${fill}"${op}></rect>`;
    }).join("");
  }

  _askSection(d, data) {
    const s = d.settings, a = data?.ask;
    const adaptive = s.ask_mode !== "fixed";
    const mode = `<div class="seg" role="group" aria-label="How to decide">${[["fixed", "Fixed"], ["adaptive", "Adaptive"]].map(([k, l]) => `<button class="${(k === "adaptive") === adaptive ? "on" : ""}" aria-pressed="${(k === "adaptive") === adaptive}" data-act="ask-mode" data-v="${k}">${l}</button>`).join("")}</div>`;
    const line = adaptive ? "Watches the floor water after the mixing valve and asks the boiler for the least that keeps it where you want it. Every step, and why, is listed on Now."
      : "Always the same temperature. Simple; nothing adjusts.";
    let body;
    if (!adaptive) {
      body = `<div class="row tall formrow"><div class="form2"><div><div class="lbl">Ask</div>${this._num("settings.ask_fixed", s.ask_fixed, { step: 0.5, min: s.mixing, max: s.ask_max, unit: "°C", aria: "Fixed temperature" })}<div class="small">Always this while a loop is open, whatever the floor water does.</div></div></div></div>`;
    } else {
      let now = "";
      if (a && a.mode === "adaptive" && a.adaptive) {
        const ad = a.adaptive;
        const [, text, pill, cls] = this._askState(a, data);
        now = `<div class="row tall wrapsm"><div class="grow"><div>Now asking ${a.flow} °C${ad.last != null ? ` · floor water ${f1(ad.last)} °C` : ""}</div><div class="sub">${text}</div></div><span class="${cls}">${pill}</span></div>`;
      }
      const f = (field, label, opts, hint) => `<div><div class="lbl">${label}</div>${this._num(`settings.${field}`, s[field], { aria: label, ...opts })}<div class="small">${hint}</div></div>`;
      const group = (name, items) => `<div class="row akgroup"><span class="lbl">${name}</span></div><div class="row tall formrow"><div class="form2">${items.join("")}</div></div>`;
      const dur = (sec) => { const m = Math.round(sec / 60); return m >= 60 && m % 60 === 0 ? `${m / 60} h` : `${m} min`; };
      const n = (v) => (typeof v === "number" ? +v.toFixed(2) : v);
      const lo = n(s.ask_want - s.ask_close), hi = n(s.ask_want + s.ask_close);
      const rules = [
        `When the first loop opens, or loops open or close, ask the value that held before with that many loops open. With none remembered yet, start at ${n(s.ask_start)} °C.`,
        `Every ${dur(s.ask_check_s)}, look at the floor water averaged since the last check. The 5 min after a change and the time the boiler makes hot water for the taps are not counted.`,
        `Floor water below ${lo} °C (wanted ${n(s.ask_want)} − ${n(s.ask_close)}): ask ${n(s.ask_step)} °C more, up to ${n(s.ask_max)} °C. Still short an hour at ${n(s.ask_max)} °C: Now says to turn the mixing-valve knob up.`,
        `Floor water between ${lo} and ${hi} °C: keep the value, and remember it for this many open loops.`,
        `Floor water above ${hi} °C at ${s.ask_down_checks > 1 ? `${s.ask_down_checks} checks in a row` : "a check"}: ask ${n(s.ask_step)} °C less, never below ${n(s.ask_min)} °C.`,
      ];
      body = `${now}${group("The floor", [
        f("ask_want", "Floor water wanted", { step: 0.5, min: 20, max: s.guard_warn - 1, unit: "°C" }, "What should reach the floor pipes. Check the floor with your hand or a thermal camera: about 25–26 °C at the surface is warm and safe for most floors."),
        f("ask_close", "Close enough", { step: 0.1, min: 0.1, max: 3, unit: "± °C" }, "Floor water this close to wanted counts as reached.")])}
      ${group("The boiler", [
        f("ask_start", "Start at", { step: 1, min: s.ask_min, max: s.ask_max, unit: "°C" }, "Asked when loops open and no value is remembered for that many yet."),
        f("ask_min", "Never ask less than", { step: 1, min: 20, max: s.ask_max, unit: "°C" }, "Below this the mixing valve starves even if the floor water looks fine for a while."),
        f("ask_max", "Never ask more than", { step: 1, min: s.mixing + 1, max: 75, unit: "°C" }, "The highest it may go, however short the floor water falls.")])}
      ${group("Steps", [
        f("ask_step", "Step", { step: 0.5, min: 0.5, max: 10, unit: "°C" }, "Added or taken off each time."),
        f("ask_check_s", "Check every", { scale: 60, step: 5, min: 5, max: 120, unit: "min" }, "The floor water settles 5–10 min after a change."),
        f("ask_down_checks", "Step down after", { step: 1, min: 1, max: 6, unit: "checks above" }, "More checks: the boiler comes down more slowly. A step up never waits.")])}
      <div class="row akgroup"><span class="lbl">What it does, with these numbers</span></div>
      <ol class="akrules">${rules.map((r) => `<li>${esc(r)}</li>`).join("")}</ol>`;
    }
    return `<section><div class="sl">Boiler temperature for the floor</div><div class="band">
      <div class="row tall"><div class="grow small">What the boiler is asked for while a floor loop is open. The mixing valve cools that water to its own setting before it reaches the floor pipes, and it only gets there when the boiler sends water well above it. Too low and the floor water falls short; too high and the boiler works harder for nothing.</div></div>
      <div class="row tall wrapsm"><div class="grow"><div>How to decide</div><div class="sub">${line}</div></div>${mode}</div>${body}</div></section>`;
  }


  // ---- History, Settings, Setup (Tasks 13–15) -----------------------------
  // ---- Settings -----------------------------------------------------------

  _clickMore(act, v, el) {
    const d = this._draft;
    if (act === "revert") { this._root.activeElement?.blur(); this._draft = this._freshDraft(); this._error = null; this._fieldErr = null; Object.assign(this._s, { editLoop: null, pk: null, acOpen: null }); this._render(); }
    else if (act === "save") this._save();
    else if (act === "vtype" && d) { const [n, t] = v.split(":"); if (n === "all") Object.values(d.loops).forEach((l) => { l.valve_type = t; }); else d.loops[n].valve_type = t; this._render(); }
    else if (act === "order" && d) {
      const [key, rid, i, dir] = v.split("|");
      if (key === "dec") { this._decOrder(rid, Number(i), Number(dir)); return; }
      const order = d[key][rid].order, a = Number(i), b = a + Number(dir);
      if (b >= 0 && b < order.length) [order[a], order[b]] = [order[b], order[a]];
      this._render();
    } else if (act === "toggle" && d) { const parts = v.split("."); let o = d; parts.slice(0, -1).forEach((p) => { o = o[p]; }); o[parts.at(-1)] = !o[parts.at(-1)]; this._render(); }
    else if (act === "roles" && d) { const [n, mode] = v.split(":"); d.shared[n] = { ...(d.shared[n] || { n: Number(n), margin: 1.5 }), roles: mode }; this._render(); }
    else if (act === "speed" && d) { d.settings.pump_speed = Number(v); this._render(); }
    else if (act === "exercise-run") this._ws({ type: "underfloor_heating/exercise/run" });
    else if (act === "pk-open") { this._s.pkq = ""; this._set({ pk: this._s.pk === v ? null : v }); }
    else if (act === "pk-pick" && d) { const [field, id] = v.split("|"); this._setPath(field, id); this._set({ pk: null, pkq: "" }); }
    else if (act === "pk-clear" && d) { this._setPath(v, null); this._set({ pk: null }); }
    else if (act === "edit-loop") this._set({ editLoop: this._s.editLoop === Number(v) ? null : Number(v), pk: null, acOpen: null });
    else if (act === "ac-pick" && d) { const i = v.lastIndexOf("|"); this._acPick(v.slice(0, i), v.slice(i + 1)); }
    else if (act === "ac-rm" && d) { const i = v.lastIndexOf("|"); this._acRemove(v.slice(0, i), v.slice(i + 1)); }
    else if (act === "ac-close") this._set({ acOpen: null, acq: "" });
    else if (act === "arule" && d) { const i = v.lastIndexOf("|"); this._ruleMode(v.slice(0, i), v.slice(i + 1)); }
    else if (act === "use-sug" && d) { for (const n of Object.keys(this._sug || {})) this._materialize(n); this._render(); }
    else if (act === "um-rm") { this._unmatched = (this._unmatched || []).filter((u) => u.id !== v); this._render(); }
    else if (act === "ha-areas") { history.pushState(null, "", "/config/areas/dashboard"); window.dispatchEvent(new CustomEvent("location-changed")); }
    else if (act === "guide") this._openGuide(v);
    else if (act === "guide-done") { this._ws({ type: "underfloor_heating/setup/restore" }); this._s.guide = null; this._loadSettings().then(() => this._set({ setup: null, tab: "Settings" })); }
    else this._clickSetup(act, v, el);
  }

  // ---- Setup ----------------------------------------------------------------
  // Four steps. Next marks a step finished; Setup reopens at the first unfinished one
  // and disappears once all four are finished. Everything stays editable in Settings.

  _finished() {
    return new Set(this._data?.setup?.finished || []);
  }

  _setupComplete() {
    const f = this._finished();
    return [1, 2, 3, 4].every((n) => f.has(n));
  }

  _nextStep() {
    const f = this._finished();
    return [1, 2, 3, 4].find((n) => !f.has(n)) || 1;
  }

  async _goStep(n, { finish = false } = {}) {
    const leaving = this._s.setup;
    if ((leaving === 1 || leaving === 2) && this._draft) {
      const saved = await this._ws({ type: "underfloor_heating/settings/save", config: this._draft });
      if (!saved) return;
      this._settings = saved;
      this._draft = JSON.parse(JSON.stringify(saved));
    }
    if (finish && leaving) {
      await this._ws({ type: "underfloor_heating/setup/finished", step: leaving });
      this._data.setup = { ...(this._data.setup || {}), finished: [...new Set([...(this._data.setup?.finished || []), leaving])] };
    }
    if (leaving === 3 && n !== 3) await this._ws({ type: "underfloor_heating/setup/restore" });
    if (n > 4) {
      await this._ws({ type: "underfloor_heating/setup/finish" });
      this._set({ setup: null, tab: "Now" });
      return;
    }
    this._s.setup = n;
    if (n === 3) {
      // Nothing moves until the owner presses Start: the valves and the pump are real.
      const first = this._firstMissing();
      this._s.cal = first === 8 && this._s.guide ? 0 : first;  // from Settings with every reading in: calibrate again
      this._s.calStarted = false;
      this._s.runSaved = false;
    }
    this._render();
  }

  // ---- Calibrate flow: 8 readings, one rotameter --------------------------------
  // 0–3: only the chosen loop open, 4–7: all six; within each part speed 1, 2, 3, then pump off.

  _calSpot(i) {
    return { part: i < 4 ? "one" : "all", speed: CAL_ORDER[i % 4] };
  }

  _calValue(i) {
    const s = this._settings.settings, { part, speed } = this._calSpot(i);
    return (part === "one" ? s.flow_one : s.flow_all)?.[String(speed)];
  }

  _firstMissing() {
    for (let i = 0; i < 8; i++) if (this._calValue(i) == null) return i;
    return 8;
  }

  _calLoop() {
    return this._s.calLoop || this._settings.settings.cal_loop || 1;
  }

  async _calibrateAt(i) {
    this._s.cal = i;
    this._s.runSaved = false;
    if (i >= 8) {
      await this._ws({ type: "underfloor_heating/setup/restore" });
      this._render();
      return;
    }
    const { part, speed } = this._calSpot(i);
    const loop = this._calLoop();
    if (part === "one" && this._data?.isolated !== loop) await this._ws({ type: "underfloor_heating/setup/isolate", n: loop });
    if (part === "all" && this._data?.isolated !== "all") await this._ws({ type: "underfloor_heating/setup/open_all" });
    if (this._settings.settings.pump_plug) await this._ws({ type: "underfloor_heating/setup/pump", on: speed !== 0 });
    this._render();
  }

  _clickSetup(act, v, el) {
    if (act === "step") this._goStep(Number(v));
    else if (act === "next") this._goStep(Number(v), { finish: true });
    else if (act === "measure") this._ws({ type: "underfloor_heating/setup/measure_start" }).then(() => this._set({ measuring: Date.now() / 1000 }));
    else if (act === "measure-done") this._ws({ type: "underfloor_heating/setup/measure_done" }).then(async (r) => { this._s.measuring = null; if (r) await this._loadSettings(); this._render(); });
    else if (act === "cal-loop") { this._s.calLoop = Number(v); if (this._s.calStarted) this._calibrateAt(this._s.cal || 0); else this._render(); }
    else if (act === "cal-start") { this._s.calStarted = true; this._calibrateAt(this._s.cal || 0); }
    else if (act === "cal-save") {
      if (el?.classList.contains("off")) return;
      const input = this._root.querySelector("#lpm");
      if (!input || input.value === "") return;
      const value = Number(input.value);
      if (!(value >= 0)) return;
      const i = this._s.cal;
      this._ws({ type: "underfloor_heating/setup/calibrate", ...this._calSpot(i), lpm: value, loop: this._calLoop() })
        .then(async () => { await this._loadSettings(); this._calibrateAt(i + 1); });
    } else if (act === "cal-skip") this._calibrateAt(Math.min(this._s.cal + 1, 8));
    else if (act === "cal-run") {
      const config = JSON.parse(JSON.stringify(this._settings));
      config.settings.pump_speed = Number(v);
      this._ws({ type: "underfloor_heating/settings/save", config }).then((saved) => {
        if (saved) { this._settings = saved; this._draft = JSON.parse(JSON.stringify(saved)); }
        this._set({ runSaved: Boolean(saved) });
      });
    }
  }

  _setupPage() {
    const step = this._s.setup, d = this._draft || this._settings, data = this._data;
    if (!d || !data) return `<main><div class="empty">Loading…</div></main>`;
    const loops = Object.values(this._settings.loops).sort((a, b) => a.n - b.n);
    const readings = [0, 1, 2, 3, 4, 5, 6, 7].filter((i) => this._calValue(i) != null).length;
    const steps = [
      ["Hardware", "6 valves · 2 sensors · pump plug"],
      ["Pump", "Speed, mixing valve, timing, guard"],
      ["Calibrate flow", `${readings} of 8 readings`],
      ["Link", "Boiler · Room Thermostat"],
    ];
    const finished = this._finished();
    const rail = `<div class="rail"><div class="band">${steps.map(([name, sub], i) => {
      const n = i + 1, ok = finished.has(n), cls = "step" + (n === step ? " current" : "") + (ok ? " done" : "");
      return `<button class="${cls}" data-act="step" data-v="${n}"><span class="num">${ok ? "✓" : n}</span><span><div class="name">${name}</div><div class="sub">${esc(sub)}</div></span></button>`;
    }).join("")}</div><div class="small" style="margin-top:12px">Finished steps are kept: Setup opens at the next one, and disappears once every step is done. Everything set here is also in Settings, and can be changed there any time.</div></div>`;
    const body = [this._step1, this._step2, this._step3, this._step4][step - 1].call(this, d, data, loops);
    if (this._s.guide) {
      return `<div class="wrap guide"><div class="content">${body}<div class="footer"><span class="spacer"></span><button class="btn primary" data-act="guide-done">Done</button></div></div></div>`;
    }
    const footer = `<div class="footer">${step > 1 ? `<button class="btn quiet" data-act="step" data-v="${step - 1}">Back</button>` : ""}<span class="spacer"></span>
      ${step < 4 ? `<button class="btn quiet" data-act="step" data-v="${step + 1}">Skip this step</button>` : ""}<button class="btn primary" data-act="next" data-v="${step + 1}">${step < 4 ? "Next" : "Finish"}</button></div>`;
    return `<div class="wrap">${rail}<div class="content">${body}${footer}</div></div>`;
  }

  _head(title, text) {
    return `<div class="head"><div class="t">${esc(title)}</div><div class="d">${esc(text)}</div></div>`;
  }

  _step1(d, data) {
    const loops = Object.values(d.loops).sort((a, b) => a.n - b.n);
    const live = Object.fromEntries(data.loops.map((l) => [l.n, l]));
    const allNo = loops.every((l) => l.valve_type === "no"), allNc = loops.every((l) => l.valve_type === "nc");
    const typeInfo = this._info("u-type", "Normally open or normally closed", "A normally open (NO) actuator lets water through when it has no power and needs power to close. A normally closed (NC) one is the reverse. The page always shows the valve, not the relay.");
    const valves = loops.map((l) => {
      const v = live[l.n]?.valve || "unknown";
      const rp = this._picker(`relay${l.n}`, `loops.${l.n}.relay`, l.relay, "relay");
      return `<div class="row tall wrapsm"><span class="lnum">${l.n}</span><div class="grow"><div>Loop ${l.n}</div><div class="mono left">${esc(l.relay)}</div></div>${rp.buttons}
        <span class="col-type"><span class="seg">${[["no", "Normally open"], ["nc", "Normally closed"]].map(([k, label]) => `<button class="${l.valve_type === k ? "on" : ""}" data-act="vtype" data-v="${l.n}:${k}">${label}</button>`).join("")}</span></span>
        <span class="col-pill"><span class="${VALVE_PILL[v][1]}">${VALVE_PILL[v][0]}</span></span></div>${rp.panel}`;
    }).join("");
    const m = data.manifold, s = d.settings, p = data.pump;
    const plugWarn = s.pump_plug && p.power_on && p.power_on !== "on"
      ? `<div class="notice error"><div class="grow"><b>The pump would stay off after a power cut.</b> If Home Assistant does not come back, valves that are open get no circulation and the floor goes cold. Set the plug to come back on.</div><button class="btn sm" data-act="pump-on">Set to on</button></div>`
      : s.pump_plug && p.power_on === "on" ? `<div class="notice plain">Good — the floor keeps circulating even if Home Assistant is down.</div>` : "";
    return `${this._head("Hardware", "Tell the module which switches open the six loop valves, which sensors sit on the manifold and which plug powers its pump.")}
      <section><div class="sl">Loop valves <span class="est">— one relay per loop on the manifold</span></div><div class="band">
        <div class="row tall wrapsm"><div class="grow"><div class="codeline">Valve type${typeInfo}</div><div class="sub">${allNo ? "All 6 normally open — they let water through when unpowered" : allNc ? "All 6 normally closed" : "Mixed valve types"}</div></div>
          <span class="seg"><button class="${allNo ? "on" : ""}" data-act="vtype" data-v="all:no">All normally open</button><button class="${allNc ? "on" : ""}" data-act="vtype" data-v="all:nc">All normally closed</button></span></div>
        ${valves}
        <div class="rnote"><span class="tag">If Zigbee drops</span><span>The valve board keeps every valve where it is, and puts it back after a power cut. Home Assistant sends each loop's wanted state again when it reconnects; until the board reports, a valve shows <b>Unknown</b>.</span></div></div></section>
      <section><div class="sl">Manifold sensors</div><div class="band">
        ${this._entityRow("Supply temperature", "Must sit after the mixing valve, on the pipe that enters the loops. Before the valve it reads boiler water and every kW figure comes out too high.", "supply", "supply", d.supply, "temp", { reading: `${f1(m.supply)} °C` })}
        ${this._entityRow("Return temperature", "On the common return, where all six loops come back together.", "ret", "ret", d.ret, "temp", { reading: `${f1(m.return)} °C` })}</div></section>
      <section><div class="sl">Manifold pump</div><div class="band">
        ${this._entityRow("Pump plug", "Leave it empty while the pump runs on its own; pump control switches on once a plug is chosen.", "plug", "settings.pump_plug", s.pump_plug, "plug", { clearable: true, optional: true })}
        ${s.pump_plug ? `<div class="row"><div class="grow"><div>After a power cut the plug comes back</div><div class="small mono left">select.${esc(s.pump_plug.split(".")[1] || "")}_power_on_behavior</div></div><span class="col-pill"><span class="${p.power_on === "on" ? "status online" : "status critical"}">${esc((p.power_on || "unknown").toUpperCase())}</span></span></div>` : ""}</div>${plugWarn}</section>`;
  }

  _step2(d, data) {
    const s = d.settings;
    const measuring = this._s.measuring;
    const minInfo = this._info("u-min", "Minimum times", "Once a loop opens it stays open at least this long, and once it closes it stays closed at least this long. A floor reacts over hours, so switching faster only wears the valves and the pump. Your own changes don't wait: a new order, a new Most loops open at once, or a loop set back to Auto applies straight away.");
    const guardInfo = this._info("u-guard", "Supply guard", "If the mixing valve sticks, hot boiler water could reach the floor. Above the warning you get a Problems item; above the cut-off every loop closes until the supply cools again.");
    const measured = data.setup?.actuator_measured;
    return `${this._head("Pump", "The pump's speed and the mixing valve are set by hand on the manifold. The module can't read them, so enter what the dials show.")}
      <section><div class="sl">Settings on the manifold</div><div class="band"><div class="row tall formrow"><div class="form2">
        <div><div class="lbl">Pump speed</div><div class="seg">${[1, 2, 3].map((n) => `<button class="${s.pump_speed === n ? "on" : ""}" data-act="speed" data-v="${n}">${n}</button>`).join("")}</div><div class="small">The switch on the pump body; the module can't read it. Flow and heat estimates use this speed. Calibration measures all three, so changing it later needs no new calibration.</div></div>
        <div><div class="lbl">Mixing valve setting</div>${this._num("settings.mixing", s.mixing, { step: 0.5, min: 20, max: 55, unit: "°C", aria: "Mixing valve" })}<div class="small">The temperature of the water entering the floor pipes: read it from the valve's knob. The boiler is asked for warmer water than this; how much warmer is worked out from the recorded floor water.</div></div></div></div></div></section>
      <section><div class="sl">Timing</div><div class="band"><div class="row tall formrow"><div class="form2">
        <div><div class="lbl">Start the pump after the first valve opens</div><span class="inpu">${this._num("settings.pump_start_s", s.pump_start_s, { scale: 60, step: 0.5, min: 0, max: 15, unit: "min", aria: "Start delay" })}<button class="btn sm" data-act="measure" ${measuring ? "disabled" : ""}>Measure</button></span><div class="small">Valve actuators take 2–4 min to open. Starting earlier pushes against shut valves.${measured ? ` Last measured: ${dur(measured)}.` : ""}</div></div>
        <div><div class="lbl">Stop the pump after the last valve closes</div>${this._num("settings.pump_stop_s", s.pump_stop_s, { scale: 60, step: 0.5, min: 0, max: 15, unit: "min", aria: "Stop delay" })}<div class="small">Lets the actuator finish closing with water still moving.</div></div></div></div>
        ${measuring ? `<div class="notice"><div class="grow"><b>Measuring — open loop 1 from the Now tab, or wait for any loop to open.</b> Watch the actuator. Press Done when its pin is fully out (or the supply pipe of the loop turns warm).</div><button class="btn sm primary" data-act="measure-done">Done</button></div>` : ""}</div></section>
      <section><div class="sl codeline">Minimum times${minInfo} <span class="est">— for every loop</span></div><div class="band"><div class="row tall formrow"><div class="form2">
        <div><div class="lbl">A loop stays open at least</div>${this._num("settings.min_open_s", s.min_open_s, { scale: 60, step: 5, min: 0, max: 480, unit: "min", aria: "Minimum open" })}<div class="small">A cold floor takes 2 h or more to feel warm, so faster switching changes nothing you'd notice.</div></div>
        <div><div class="lbl">A loop stays closed at least</div>${this._num("settings.min_closed_s", s.min_closed_s, { scale: 60, step: 5, min: 0, max: 480, unit: "min", aria: "Minimum closed" })}<div class="small">Stops the valves and the pump chattering around the target.</div></div></div></div></div></section>
      <section><div class="sl codeline">Supply guard${guardInfo} <span class="est">— in case the mixing valve fails</span></div><div class="band"><div class="row tall formrow"><div class="form2">
        <div><div class="lbl">Warn when supply is above</div>${this._num("settings.guard_warn", s.guard_warn, { step: 0.5, min: 25, max: 75, unit: "°C", aria: "Warning" })}<div class="small">Mixing valve ${s.mixing} °C + ${s.guard_warn - s.mixing}.</div></div>
        <div><div class="lbl">Close every loop above</div>${this._num("settings.guard_cut", s.guard_cut, { step: 0.5, min: 25, max: 75, unit: "°C", aria: "Cut-off" })}<div class="small">Mixing valve + ${s.guard_cut - s.mixing}. Loops reopen once supply is back under the warning level.</div></div></div></div></div></section>`;
  }

  _valveTiles(data, loops) {
    const state = (n) => data.loops.find((x) => x.n === n)?.valve;
    const cls = (v) => (v === "open" || v === "opening" || v === "closing" ? v : "");
    return `<div class="valves">${loops.map((l) => { const v = state(l.n); return `<div class="${cls(v)}" title="Loop ${l.n} · ${v || "unknown"}">${l.n}</div>`; }).join("")}</div>
      <div class="vlegend"><span><i class="o"></i>open</span><span><i class="g"></i>opening</span><span><i class="c"></i>closing</span></div>`;
  }

  _moving(data) {
    // The actuators are still travelling: any valve opening or closing.
    const moving = data.loops.some((x) => x.valve === "opening" || x.valve === "closing");
    const act = this._settings.settings.actuator_s || 180;
    const left = data.isolated_since ? Math.max(1, Math.ceil((data.isolated_since + act - Date.now() / 1000) / 60)) : Math.ceil(act / 60);
    return { moving, left, act };
  }

  _step3(_d, data, loops) {
    const i = Math.min(this._s.cal ?? 0, 8);
    const s = this._settings.settings;
    const cl = this._calLoop();
    const done = i >= 8;
    const started = done || this._s.calStarted;
    const { part, speed } = this._calSpot(Math.min(i, 7));
    const mv = this._moving(data);
    const set = part === "one" ? data.isolated === cl : data.isolated === "all";
    const wait = !done && (!set || mv.moving);
    const plug = Boolean(s.pump_plug);
    const pumpDo = speed === 0
      ? (plug ? "The module has switched the pump plug off." : "Switch the pump off — its switch, or pull the plug.")
      : `Set the switch on the pump body to ${speed}.${plug && i % 4 === 0 ? " The pump plug is on." : ""}`;
    const instruction = !started ? `Ready when you are. Nothing has moved yet.`
      : done ? "All 8 readings saved. Which speed should the pump run on?"
      : wait ? (part === "all" ? "Opening all six loops…" : `Opening loop ${cl}, closing the rest…`)
        : `${pumpDo} Then read rotameter ${cl}.`;
    const detail = !started ? (part === "one"
        ? `Start opens loop ${cl} and closes the other five — about ${Math.round(mv.act / 60)} min. After the ${4 - (i % 4)} reading${4 - (i % 4) === 1 ? "" : "s"} with only loop ${cl}, all six open. Every loop goes back to how it was when you finish or leave.`
        : `Start opens all six loops — about ${Math.round(mv.act / 60)} min. Every loop goes back to how it was when you finish or leave.`)
      : done ? "Leave the switch on the pump body there. Change it any time in Settings → Manifold: every speed is measured, so the estimates follow."
      : wait ? `Valves moving · about ${mv.left} min left. Meanwhile: ${pumpDo.charAt(0).toLowerCase()}${pumpDo.slice(1)}`
        : speed === 0 ? "Wait until the float stops falling, then read its top edge. It may read zero."
          : "Read the top edge of the float — it settles a few seconds after the switch.";
    const title = done ? "All readings in" : part === "all" ? "Part 2 · all six loops open" : `Part 1 · only loop ${cl} open`;
    const picker = i === 0 ? `<div class="row tall wrapsm"><div class="grow"><div>Rotameter to read</div><div class="sub">Any loop works: the flows are close. Pick the tube that's easiest to see.</div></div>
      <span class="seg" role="group" aria-label="Rotameter to read">${loops.map((l) => `<button class="${l.n === cl ? "on" : ""}" data-act="cal-loop" data-v="${l.n}">${l.n}</button>`).join("")}</span></div>` : "";
    const plan = loops.map((l) => `<div class="${part === "all" || l.n === cl ? "open" : ""}" title="Loop ${l.n} · ${part === "all" || l.n === cl ? "will open" : "will close"}">${l.n}</div>`).join("");
    const action = !started
      ? `<span class="inpu"><button class="btn primary" data-act="cal-start">${part === "one" ? `Start — open loop ${cl}, close the rest` : "Start — open all six"}</button></span>`
      : done
      ? `<span class="pumpchk"><span class="seg" role="group" aria-label="Pump speed to run">${[1, 2, 3].map((x) => `<button class="${s.pump_speed === x ? "on" : ""}" data-act="cal-run" data-v="${x}">${x}</button>`).join("")}</span>${this._s.runSaved ? `<span class="status online">Saved to Settings</span>` : ""}</span>`
      : `<span class="inpu">${stepperHtml(`<input id="lpm" class="inp" type="number" step="0.1" min="0" inputmode="decimal" placeholder="0.0" aria-label="Litres per minute">`, { min: 0 })}<span class="small">l/min</span><button class="btn sm primary${wait ? " off" : ""}" data-act="cal-save"${wait ? ' aria-disabled="true"' : ""}>${wait ? "Waiting for the valves…" : "Save reading"}</button><button class="btn sm quiet" data-act="cal-skip">Skip</button></span>`;
    const row = (name, base) => `<tr><td class="part">${esc(name)}</td>${CAL_ORDER.map((k, j) => {
      const at = base + j, val = this._calValue(at), cur = at === i;
      return `<td class="num${cur ? " cur" : val == null ? " pend" : ""}">${cur ? (started ? "reading…" : "next") : val == null ? "—" : f1(val)}</td>`;
    }).join("")}</tr>`;
    return `${this._head("Calibrate flow", "The rotameter on the manifold — the little glass tube with a float — shows the water through one loop. Read it at each pump speed and with the pump off: first with one loop open, then with all six. The valves move only twice; the eight readings themselves take seconds. Flow times the supply–return difference gives the floor's output in kW.")}
      <div class="moves"><b>This moves the real valves, twice.</b> Part 1 opens loop ${cl} and closes the rest; part 2 opens all six. Each change takes about ${Math.round(mv.act / 60)} min. In between you only change the pump. When you finish or leave, every loop goes back to how it was.</div>
      <section><div class="sl">${title} <span class="est">— reading ${Math.min(i + 1, 8)} of 8</span></div><div class="band">${picker}<div class="row tall"><div class="grow">
        <div class="progress"><div style="width:${(i / 8) * 100}%"></div></div>
        <div class="t" style="font:700 20px/1.3 Barlow;margin:12px 0 6px">${esc(instruction)}</div><div class="sub">${esc(detail)}</div>
        ${!started ? `<div style="margin:12px 0;display:flex;flex-direction:column;gap:8px"><div class="valves">${plan}</div><div class="small">What Start sets: blue loops open, the rest close.</div></div>` : ""}
        ${started && !done && (wait || i % 4 === 0) ? `<div style="margin:12px 0;display:flex;flex-direction:column;gap:8px">${this._valveTiles(data, loops)}</div>` : '<div style="height:12px"></div>'}
        ${action}</div></div></div></section>
      <section><div class="sl">Readings · l/min through one loop</div><div class="band tscroll"><table class="ctable"><tr><th></th>${CAL_ORDER.map((k) => `<th class="num">${k ? "Speed " + k : "Pump off"}</th>`).join("")}</tr>
        ${row(`Loop ${cl} alone`, 0)}${row("All six open", 4)}</table></div>
        <div class="notice plain" style="margin-top:12px">Rotameters are accurate to about ±10–15 %. That's enough to compare days and rooms; charts mark these figures "≈ estimate". With the pump plug off the module uses the pump-off row; with 2–5 loops open it estimates between the two rows.</div></section>`;
  }

  _step4(_d, data) {
    const row = (domain, name, what) => {
      const on = Boolean(data.links?.[domain]);
      return `<div class="row tall wrapsm"><div class="grow"><div>${name}</div><div class="sub">${what}</div></div><span class="col-acts">${on
        ? `<span class="status online">Linked</span><button class="btn sm quiet" data-act="unlink" data-v="${domain}">Undo</button>`
        : `<button class="btn sm primary" data-act="link" data-v="${domain}">Link</button>`}</span></div>`;
    };
    const fm = data.floor_minimum;
    const mapped = Object.values(this._settings.loops).filter((l) => l.rooms.length || (l.areas || []).length);
    const roomsText = mapped.length ? mapped.map((l) => `${fullName(l)}`).join(", ") : "Rooms";
    return `${this._head("Link other modules", "Underfloor heating works on its own. Linking lets the boiler and the rooms use what it knows. You can change this later in Settings.")}
      <section><div class="sl">Modules found</div><div class="band">
        ${row("ebus_boiler", "Boiler", `While a floor loop is open, the boiler is asked for warm enough water: now ${fm.flow} °C, worked out from what the floor water does. The boiler page shows the manifold.`)}
        ${row("room_thermostat", "Room Thermostat", `${esc(roomsText)} get the floor as a heat source once Room Thermostat sends room demands. Rooms open their loops; this module runs the pump.`)}</div></section>`;
  }

  _input(e) {
    const el = e.target;
    if (el.dataset.pkSearch) { this._s.pkq = el.value; this._render(); return; }
    if (el.dataset.ac) {
      if (e.type === "input") { this._s.acOpen = el.dataset.ac; this._s.acq = el.value; this._s.acHi = 0; this._render(); }
      return;
    }
    if (!this._draft || !el.dataset.field) return;
    const ar = /^area_rules\.([^.]+)\./.exec(el.dataset.field);
    if (ar) this._touchArea(ar[1]);
    if (el.dataset.field.startsWith("dec.")) {
      const n = Number(el.value), rid = el.dataset.field.slice(4, -".most_open".length);
      if (el.value !== "" && Number.isFinite(n)) this._decSet(rid, { most_open: n });
      if (e.type === "change") this._render(); else this._refreshSaveBar();
      return;
    }
    const parts = el.dataset.field.split(".");
    let o = this._draft;
    for (const p of parts.slice(0, -1)) o = o[p] ??= {};
    const key = parts.at(-1);
    if (el.tagName === "SELECT") o[key] = el.value || null;
    else if (el.type === "range") { o[key] = Number(el.value); this._render(); return; }
    else if (el.type === "number") {
      const n = Number(el.value);
      if (el.value === "" && el.dataset.nullable) { o[key] = null; this._refreshSaveBar(); return; }
      if (el.value === "" || !Number.isFinite(n)) return;
      o[key] = n * Number(el.dataset.scale || 1);
    } else o[key] = el.value.trim() || (el.dataset.nullable ? null : "");
    if (this._fieldErr && this._fieldErr.field === el.dataset.field) { this._fieldErr = null; this._render(); return; }
    if (e.type === "change") this._render();
    else this._refreshSaveBar();
  }

  async _save() {
    const bad = this._checkLimits();
    if (bad) { this._fieldErr = bad; this._render(); requestAnimationFrame(() => this._gotoErr()); return; }
    try {
      this._error = null;
      const saved = await this._hass.callWS({ type: "underfloor_heating/settings/save", config: this._draft });
      this._settings = saved;
      this._draft = JSON.parse(JSON.stringify(saved));
      this._sug = {}; this._sugRules = {}; this._unmatched = []; this._migrating = false;
      this._fieldErr = null;
      this._loadAreas().then(() => { if (this._draft) this._suggestFor(this._draft); this._render(); });
      this._savedAt = Date.now();
      setTimeout(() => this._render(), 3100);
      this._render();
    } catch (err) {
      this._refused(err);
    }
  }

  _openFieldFor(field) {
    const m = /^loops\.(\d)\./.exec(field);
    if (m) this._s.editLoop = Number(m[1]);
    const r = /^area_rules\.([^.]+)\./.exec(field);
    const l = r && Object.values(this._draft?.loops || {}).find((x) => (x.areas || []).includes(r[1]));
    if (l) this._s.editLoop = l.n;
  }

  _num(field, value, { scale = 1, step = 1, min = null, max = null, unit = "", aria = "", nullable = false } = {}) {
    const shown = value == null ? "" : Math.round((value / scale) * 100) / 100;
    const input = `<input class="inp num" type="number" inputmode="decimal" step="${step}"${nullable ? " data-nullable=1" : ""}${min != null ? ` min="${min}"` : ""}${max != null ? ` max="${max}"` : ""} data-field="${field}" data-scale="${scale}" value="${shown}" aria-label="${esc(aria)}">`;
    const err = this._fieldErrFor(field);
    return `<span class="inpu">${stepperHtml(input, { min, max, value: shown, err })}<span class="small">${unit}</span>${ferrHtml(err)}</span>`;
  }

  _text(field, value, aria, { nullable = false, placeholder = "" } = {}) {
    return `<input class="inp" type="text" data-field="${field}"${nullable ? " data-nullable=1" : ""} value="${esc(value ?? "")}" placeholder="${esc(placeholder)}" aria-label="${esc(aria)}">`;
  }

  /** How many of a room's loops share "most loops open at once": its always-open loops do not. */
  _ownLoops(d, r) {
    return r.order.filter((m) => !d.loops[String(m)]?.always_open).length;
  }

  /** Leading, Standby, or Always open: an always-open loop takes no place among the leaders. */
  _orderRole(d, r, n) {
    if (d.loops[String(n)]?.always_open) return `<span class="role lead">Always open</span>`;
    const lead = r.order.filter((m) => !d.loops[String(m)]?.always_open).indexOf(n) < r.most_open;
    return `<span class="role${lead ? " lead" : ""}">${lead ? "Leading" : "Standby"}</span>`;
  }

  _tog(path, on, aria) {
    return `<button class="tog${on ? " on" : ""}" role="switch" aria-checked="${on}" aria-label="${esc(aria)}" data-act="toggle" data-v="${path}"><span class="track"></span>${on ? "On" : "Off"}</button>`;
  }

  // ---- entity pickers: a Change button opens a search over fitting entities ----

  _entityName(id) {
    return this._hass?.states?.[id]?.attributes?.friendly_name || id;
  }

  // kind: "relay" | "temp" | "plug" | "window"
  _fits(st, kind) {
    const [domain] = st.entity_id.split(".");
    const dc = st.attributes?.device_class;
    if (kind === "relay" || kind === "plug") return domain === "switch" || domain === "input_boolean";
    if (kind === "temp") return (domain === "sensor" && (dc === "temperature" || st.attributes?.unit_of_measurement === "°C")) || domain === "input_number";
    if (kind === "window") return domain === "binary_sensor" && ["window", "door", "opening", "garage_door"].includes(dc);
    return false;
  }

  _picker(key, field, current, kind, { clearable = false, first = [], tag = null } = {}) {
    const open = this._s.pk === key;
    const buttons = `<button class="btn sm quiet" data-act="pk-open" data-v="${esc(key)}" aria-expanded="${open}">${current ? "Change" : "Choose"}</button>${
      clearable && current ? `<button class="btn sm quiet" data-act="pk-clear" data-v="${esc(field)}" aria-label="Clear" title="Clear">✕</button>` : ""}`;
    if (!open) return { buttons, panel: "" };
    const q = (this._s.pkq || "").toLowerCase();
    const states = Object.values(this._hass?.states || {}).filter((st) => this._fits(st, kind))
      .map((st) => ({ id: st.entity_id, name: st.attributes?.friendly_name || st.entity_id }))
      .filter((o) => !q || (o.name + " " + o.id).toLowerCase().includes(q))
      .map((o) => ({ ...o, rank: first.includes(o.id) ? 0 : 1, note: tag ? tag(o.id) : "" }))
      .sort((a, b) => a.rank - b.rank || (!!a.note - !!b.note) || a.name.localeCompare(b.name)).slice(0, 60);
    const panel = `<div class="picker"><input class="inp" type="search" data-pk-search="1" value="${esc(this._s.pkq || "")}" placeholder="Search entities…" autocomplete="off" aria-label="Search entities">
      <div class="pk-results">${states.length ? states.map((o) => `<button class="${o.id === current ? "on" : ""}" data-act="pk-pick" data-v="${esc(field)}|${esc(o.id)}"><b>${esc(o.name)}</b><small>${esc(o.id)}${o.note ? ` · <span class="pk-note">${esc(o.note)}</span>` : ""}</small></button>`).join("")
        : `<div class="small" style="padding:10px 12px">Nothing of that kind${q ? " matches" : " in this house"}.</div>`}</div></div>`;
    return { buttons, panel };
  }

  /** A picker as a field: the chosen entity's name, id and reading in a box with ▼; the whole box opens the search. */
  _pickBox(key, field, current, kind, { first = [], tag = null, placeholder = "Choose…", warnTag = false } = {}) {
    const p = this._picker(key, field, current, kind, { first, tag });
    const open = this._s.pk === key;
    const st = current ? this._hass?.states?.[current] : null;
    const name = current ? st?.attributes?.friendly_name || current : placeholder;
    const reading = st && kind === "temp" ? ` · ${st.state}${st.attributes?.unit_of_measurement || ""}` : "";
    const note = current && tag ? tag(current) : "";
    const btn = `<button type="button" class="pkbox${open ? " open" : ""}${note && warnTag ? " warn" : ""}${current ? "" : " empty"}" data-act="pk-open" data-v="${esc(key)}" aria-expanded="${open}" aria-label="${esc(current ? `${name}, change` : placeholder)}">
      <span class="pkb-main"><span class="pkb-name">${esc(name)}${esc(reading)}</span>${current ? `<span class="pkb-id">${esc(current)}</span>` : ""}</span></button>`;
    return { box: btn, panel: p.panel ? `<div class="rs-panel">${p.panel}</div>` : "", note };
  }

  _setPath(path, value) {
    const parts = path.split(".");
    let o = this._draft;
    for (const p of parts.slice(0, -1)) o = o[p] ??= {};
    o[parts.at(-1)] = value;
  }

  _entityRow(title, sub, key, field, current, kind, { clearable = false, reading = "", optional = false } = {}) {
    const p = this._picker(key, field, current, kind, { clearable });
    return `<div class="row tall wrapsm"><div class="grow"><div>${esc(title)}${optional ? '<span class="optional">optional</span>' : ""}</div><div class="mono left">${esc(current || "none")}</div>${sub ? `<div class="sub">${esc(sub)}</div>` : ""}</div>${
      reading ? `<span class="col-read">${reading}</span>` : ""}${p.buttons}</div>${p.panel}`;
  }

  async _openGuide(guide) {
    // A guide reads the saved configuration: save what is being edited first.
    if (this._draft && JSON.stringify(this._draft) !== JSON.stringify(this._settings)) {
      const saved = await this._ws({ type: "underfloor_heating/settings/save", config: this._draft });
      if (!saved) return;
      this._settings = saved;
    }
    this._draft = JSON.parse(JSON.stringify(this._settings));
    if (guide === "setup") { this._s.guide = null; this._s.setup = null; this._goStep(this._nextStep()); return; }
    this._s.guide = guide;
    this._s.setup = null;
    this._goStep(3);
  }

  _settingsTab() {
    const d = this._draft, data = this._data;
    if (!d) return `<main><div class="empty">Loading settings…</div></main>`;
    const s = d.settings, liveLoops = Object.fromEntries((data?.loops || []).map((l) => [l.n, l]));
    const loops = Object.values(d.loops).sort((a, b) => a.n - b.n);
    const liveRooms = data ? Object.fromEntries(data.rooms.map((r) => [r.id, r])) : {};
    const sec = [];

    // Manifold
    const m = data?.manifold || {};
    sec.push(`<section><div class="sl">Manifold</div><div class="band">
      ${this._entityRow("Supply temperature", "After the mixing valve, on the pipe that enters the loops.", "supply", "supply", d.supply, "temp", { reading: `${f1(m.supply)} °C` })}
      ${this._entityRow("Return temperature", "On the common return, where all six loops come back together.", "ret", "ret", d.ret, "temp", { reading: `${f1(m.return)} °C` })}
      ${this._entityRow("Pump plug", "The smart plug that powers the manifold pump. Without one the pump runs on its own and is shown as not controlled.", "plug", "settings.pump_plug", s.pump_plug, "plug", { clearable: true, optional: true })}
      <div class="row tall formrow"><div class="form2">
        <div><div class="lbl">Speed setting on the pump</div><div class="seg" role="group">${[1, 2, 3].map((n) => `<button class="${s.pump_speed === n ? "on" : ""}" data-act="speed" data-v="${n}">${n}</button>`).join("")}</div><div class="small">Set by hand on the pump body; the module can't read it. Flow and heat estimates use this speed, and the pump-off readings while the plug is off. Changing it clears the floor water data.</div></div>
        <div><div class="lbl">Mixing valve setting</div>${this._num("settings.mixing", s.mixing, { step: 0.5, min: 20, max: 55, unit: "°C", aria: "Mixing valve" })}<div class="small">The temperature of the water entering the floor pipes: read it from the valve's knob. Not the floor surface, which stays much cooler. Changing it clears the floor water data, because the old numbers no longer apply.</div></div>
        <div><div class="lbl">Start the pump after the first valve opens</div>${this._num("settings.pump_start_s", s.pump_start_s, { scale: 60, step: 0.5, min: 0, max: 15, unit: "min", aria: "Start delay" })}<div class="small">Valve actuators need 2–4 min to open.${data?.setup?.actuator_measured ? ` Measured on yours: ${dur(data.setup.actuator_measured)}.` : ""}</div></div>
        <div><div class="lbl">Stop the pump after the last valve closes</div>${this._num("settings.pump_stop_s", s.pump_stop_s, { scale: 60, step: 0.5, min: 0, max: 15, unit: "min", aria: "Stop delay" })}</div>
      </div></div>
      <div class="row tall wrapsm"><div class="grow"><div>Flow through one loop · l/min</div><div class="sub">Rotameter readings through one loop. Type them here, or let Calibrate flow set the valves and the pump for you. With 2–5 loops open the module estimates between the two rows.</div></div><button class="btn sm quiet" data-act="guide" data-v="cal">${Object.keys(s.flow_one || {}).length ? "Calibrate again" : "Calibrate"}</button></div>
      <div class="tscroll"><table class="ctable"><tr><th></th>${CAL_ORDER.map((k) => `<th class="num">${k ? "Speed " + k : "Pump off"}</th>`).join("")}</tr>
        ${[["One loop open", "flow_one"], ["All six open", "flow_all"]].map(([name, key]) => `<tr><td class="part">${name}</td>${CAL_ORDER.map((k) => { const v = s[key]?.[String(k)]; return `<td class="num${k === s.pump_speed ? " cur" : ""}">${this._num(`settings.${key}.${k}`, v, { step: 0.1, min: 0, max: 20, aria: `${name} · ${k ? "speed " + k : "pump off"} · l/min`, nullable: true })}</td>`; }).join("")}</tr>`).join("")}</table></div></div></section>`);

    sec.push(this._askSection(d, data));

    // Loops: one row each, Edit opens the loop's editor in place
    sec.push(this._loopsSection(d, loops, liveLoops));

    const minInfo = this._info("s-min", "Minimum times", `Once a loop opens it stays open at least ${Math.round(s.min_open_s / 60)} min, and once it closes it stays closed at least ${Math.round(s.min_closed_s / 60)} min, even if the room crosses its target in between. A floor reacts over hours, so switching faster only wears the valves and the pump without changing comfort. Your own changes don't wait: a new order, a new Most loops open at once, or a loop set back to Auto applies straight away.`);
    sec.push(`<section><div class="sl codeline">Minimum times${minInfo} <span class="est">— for every loop</span></div><div class="band"><div class="row tall formrow"><div class="form2">
      <div><div class="lbl">A loop stays open at least</div>${this._num("settings.min_open_s", s.min_open_s, { scale: 60, step: 5, min: 0, max: 480, unit: "min", aria: "Minimum time open" })}<div class="small">Frost protection and the supply guard can still close or open a loop early.</div></div>
      <div><div class="lbl">A loop stays closed at least</div>${this._num("settings.min_closed_s", s.min_closed_s, { scale: 60, step: 5, min: 0, max: 480, unit: "min", aria: "Minimum time closed" })}<div class="small">Keeps valves and the manifold pump from chattering around the target.</div></div></div></div></div></section>`);

    // Rooms with several loops, shared loops (unchanged behaviour); with areas, on their deciders
    const view = this._roomView(d);
    sec.push(view.areas ? this._multiAreasSection(view, d, liveLoops, liveRooms) : this._multiRoomsSection(view, data, liveLoops, liveRooms));
    sec.push(this._sharedSection(view, data, liveLoops, liveRooms));

    const guardInfo = this._info("s-guard", "Supply guard", `The mixing valve should keep floor water at ${s.mixing} °C. If it sticks, hot boiler water could reach the floor. Above the warning you get a Problems item; above the cut-off every loop closes until the supply cools again.`);
    sec.push(`<section><div class="sl codeline">Supply guard${guardInfo} <span class="est">— in case the mixing valve fails</span></div><div class="band"><div class="row tall formrow"><div class="form2">
      <div><div class="lbl">Warn when supply is above</div>${this._num("settings.guard_warn", s.guard_warn, { step: 0.5, min: 25, max: 75, unit: "°C", aria: "Warning" })}<div class="small">Mixing valve ${s.mixing} °C + ${s.guard_warn - s.mixing}. Shows on Problems and as a Home Assistant problem sensor.</div></div>
      <div><div class="lbl">Close every loop above</div>${this._num("settings.guard_cut", s.guard_cut, { step: 0.5, min: 25, max: 75, unit: "°C", aria: "Cut-off" })}<div class="small">Mixing valve + ${s.guard_cut - s.mixing}. Loops reopen once supply is back under the warning level for 10 min.</div></div></div></div>
      <div class="row"><div class="grow small">Optional hardware backup: a floor maximum-temperature thermostat on the supply pipe, wired to the boiler's Burner-off contact, stops the burner even if Home Assistant is down. The boiler then shows S.39 (contact open) or F.86 (external safety cut-out).</div></div></div></section>`);

    // Open windows: a switch, then the delay and a window sensor per floor room
    const floorRooms = this._floorItems(d, view);
    const winRows = floorRooms.map((r) => {
      const st = r.window_sensor ? this._hass?.states?.[r.window_sensor] : null;
      const pill = !r.window_sensor ? "" : !st || ["unavailable", "unknown"].includes(st.state) ? `<span class="status warn">Unknown</span>` : st.state === "on" ? `<span class="status waiting">Open</span>` : `<span class="status offline">Closed</span>`;
      const p = this._picker(`win-${r.id}`, `${r.path}.window_sensor`, r.window_sensor, "window", { clearable: true });
      return `<div class="row tall wrapsm"><div class="grow"><div>${esc(r.name)}</div><div class="mono left">${esc(r.window_sensor || "No window sensor")}</div></div><span class="col-pill">${pill}</span>${p.buttons}</div>${p.panel}`;
    }).join("");
    sec.push(`<section><div class="sl">Open windows</div><div class="band">
      <div class="row tall"><div class="grow"><div>Pause floor loops while a window is open</div><div class="sub">Short airing doesn't close a loop: the floor keeps giving off heat either way. Frost protection still wins. Room Thermostat's window states count too, once it sends them.</div></div>${this._tog("settings.window_pause", s.window_pause, "Pause floor loops while a window is open")}</div>
      ${s.window_pause ? `<div class="row tall formrow"><div class="form2"><div><div class="lbl">Pause after the window has been open</div>${this._num("settings.window_delay_s", s.window_delay_s, { scale: 60, step: 1, min: 0, max: 120, unit: "min", aria: "Window delay" })}</div></div></div>
        ${winRows || `<div class="row"><div class="grow small">Assign rooms to loops to choose their window sensors.</div></div>`}` : ""}</div></section>`);

    // Floor surface limit: off by default, needs a floor sensor
    const surfInfo = this._info("s-surf", "Floor surface limit", "The warmest the floor surface may get. SPC and vinyl usually allow about 27 °C, tile 29 °C. Supply and return temperatures can't tell how warm the surface is, so the limit needs a sensor in the floor: the loop closes at the limit and may open again 1 °C below it.");
    const surfRows = floorRooms.map((r) => {
      const p = this._picker(`floor-${r.id}`, `${r.path}.floor_sensor`, r.floor_sensor, "temp", { clearable: true });
      return `<div class="floorrow"><div><div>${esc(r.name)}</div><div class="sub">${r.order.length > 1 ? "Loops " + r.order.join(", ") : "Loop " + r.order[0]}</div></div>
        ${this._num(`${r.path}.surface_max`, r.surface_max, { step: 0.5, min: 20, max: 35, unit: "°C max", aria: `${r.name} maximum surface` })}
        <div class="fsensor"><span class="mono">${esc(r.floor_sensor || "No floor sensor · not limited")}</span><span>${p.buttons}</span></div></div>${p.panel}`;
    }).join("");
    sec.push(`<section><div class="sl codeline">Floor surface limit${surfInfo} <span class="est">— optional, needs a floor sensor</span></div><div class="band">
      <div class="row tall"><div class="grow"><div>Close a loop when its floor surface gets too warm</div><div class="sub">Supply and return temperatures can't tell how warm the floor surface is, so this works only with a sensor in the floor. The supply guard protects the floor either way.</div></div>${this._tog("settings.surface_limit", s.surface_limit, "Floor surface limit")}</div>
      ${s.surface_limit ? surfRows || `<div class="row"><div class="grow small">Assign rooms to loops to set their limits.</div></div>` : ""}</div></section>`);

    const ex = s.exercise, exData = data?.exercise || {};
    const exInfo = this._info("s-ex", "Summer exercise", "Valve pins and pumps can seize after months without moving. Once a week outside the heating season, each loop is moved in turn for 10 min while the pump runs.");
    const lastRun = exData.last ? new Date(exData.last * 1000).toLocaleString([], { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "never";
    sec.push(`<section><div class="sl codeline">Summer exercise${exInfo}</div><div class="band">
      <div class="row tall"><div class="grow"><div>Exercise every valve and the pump once a week outside the heating season</div><div class="sub">Each loop in turn for ${ex.minutes} min. Normally open valves rest open in summer, so each one closes and reopens. Sundays at ${String(ex.hour).padStart(2, "0")}:00.</div></div>${this._tog("settings.exercise.enabled", ex.enabled, "Summer exercise")}</div>
      <div class="row"><div class="grow small">Last run</div><span class="val">${esc(lastRun)}</span></div>
      <div class="row"><div class="grow small">Next run</div><span class="val">${data?.season ? "after the heating season ends" : "Sunday " + String(ex.hour).padStart(2, "0") + ":00"}</span><button class="btn sm" data-act="exercise-run" ${exData.running ? "disabled" : ""}>${exData.running ? "Running…" : "Run now"}</button></div></div></section>`);

    if (!this._linked("room_thermostat")) {
      sec.push(`<section><div class="sl">Heating season</div><div class="band"><div class="row tall"><div class="grow"><div>It is the heating season</div><div class="sub">Room Thermostat is not linked, so this switch decides the season. Out of season no floor minimum is sent and the summer exercise can run.</div></div>${this._tog("settings.season", s.season, "Heating season")}</div></div></section>`);
    }

    sec.push(this._lk.html());

    const left = 4 - [1, 2, 3, 4].filter((n) => this._finished().has(n)).length;
    sec.push(`<section><div class="sl">Guides <span class="est">— step-by-step help; everything they set is also here in Settings</span></div><div class="band">
      ${left ? `<div class="row tall"><div class="grow"><div>Setup</div><div class="sub">${4 - left} of 4 steps done · next: ${["Hardware", "Pump", "Calibrate flow", "Link"][this._nextStep() - 1]}. Setup disappears once every step is done.</div></div><button class="btn sm" data-act="guide" data-v="setup">Continue</button></div>` : ""}
      <div class="row tall"><div class="grow"><div>Calibrate flow</div><div class="sub">8 rotameter readings at speeds 1–3 and pump off: first with one loop open, then with all six. The valves move twice, about 3 min each.</div></div><button class="btn sm" data-act="guide" data-v="cal">Open</button></div></div></section>`);
    return `<main>${sec.join("")}</main>`;
  }

  // ---- Areas: what each loop heats, and who decides each area ------------------------------------
  // Areas come from Home Assistant. An area in a Room Thermostat room is decided by that room; any
  // other by its rule here (and an area in a room keeps a rule for when the room no longer decides it).
  // Until areas are saved the loops run on the old rooms, as before. The page then shows areas
  // suggested from those rooms, dashed and outside the draft: they become real only when the owner
  // presses "Use suggested areas" or changes that loop's areas or rules, and are saved only by Save.

  async _loadAreas() {
    try {
      this._areaInfo = await this._hass.callWS({ type: "underfloor_heating/areas" });
    } catch (_e) {
      this._areaInfo = null;
    }
  }

  _areaMode() {
    return Object.values(this._settings?.loops || {}).some((l) => (l.areas || []).length);
  }

  _freshDraft() {
    const d = JSON.parse(JSON.stringify(this._settings));
    d.area_rules ??= {};
    d.area_settings ??= {};
    for (const l of Object.values(d.loops)) l.areas ??= [];
    this._suggestFor(d);
    return d;
  }

  /** Suggestions sit beside the draft, never in it. */
  _suggestFor(d) {
    this._sug = {};
    this._sugRules = {};
    this._unmatched = [];
    const sug = this._areaInfo?.suggested;
    if (sug) {  // with areas saved in part, the server suggests only for the loops still on their old rooms
      for (const [n, list] of Object.entries(sug.loops || {})) if (d.loops[n] && list.length && !d.loops[n].areas.length) this._sug[n] = new Set(list);
      this._sugRules = JSON.parse(JSON.stringify(sug.rules || {}));
      this._unmatched = (sug.unmatched || []).map((u) => ({ ...u }));
    }
    this._migrating = !this._areaMode() && (Object.keys(this._sug).length > 0 || this._unmatched.length > 0);
  }

  /** A loop's suggested areas become real draft areas, with their suggested rules. */
  _materialize(n) {
    const set = this._sug?.[n];
    if (!set || !this._draft) return;
    const l = this._draft.loops[n];
    l.areas = [...new Set([...(l.areas || []), ...set])];
    for (const a of set) if (this._sugRules[a] && !this._draft.area_rules[a]) this._draft.area_rules[a] = { ...this._sugRules[a] };
    delete this._sug[n];
  }

  _touchArea(a) {
    for (const [n, set] of Object.entries(this._sug || {})) if (set.has(a)) this._materialize(n);
  }

  /** The areas a loop shows: its draft areas, or while untouched, the suggested ones. */
  _shownAreas(l) {
    const sug = this._sug?.[String(l.n)];
    return sug ? [...(l.areas || []), ...[...sug].filter((a) => !(l.areas || []).includes(a))] : l.areas || [];
  }

  _ruleOf(d, a) {
    return d.area_rules?.[a] || this._sugRules?.[a] || {};
  }

  _areaList() {
    if (this._areaInfo?.areas) return this._areaInfo.areas;
    return Object.values(this._hass?.areas || {}).map((a) => ({ id: a.area_id, name: a.name, room: null, sensors: [] }))
      .sort((a, b) => a.name.localeCompare(b.name));
  }

  _areaById(id) {
    return this._areaList().find((a) => a.id === id) || null;
  }

  _areaName(id) {
    return this._areaById(id)?.name || this._hass?.areas?.[id]?.name || id;
  }

  _who(id) {
    const room = this._areaById(id)?.room;
    if (room) return `Room Thermostat: ${room.name}`;
    return this._areaInfo?.rt_update ? "Update Room Thermostat to use its rooms here" : "no thermostat room";
  }

  /** Who decides an area, as the server works it out: {kind, id, label, name}. */
  _decOf(d, area, seen = []) {
    const room = this._areaById(area)?.room;
    if (room) return { kind: "rt", id: room.id, label: room.name, name: room.name };
    const r = this._ruleOf(d, area), name = this._areaName(area);
    if (r.mode === "sensor" && r.sensor) return { kind: "sensor", id: `area:${area}`, label: "own sensor", name };
    if (r.mode === "keep_warm") return { kind: "keep_warm", id: `area:${area}`, label: "kept warm all season", name };
    if (r.mode === "follow" && r.follow_area && r.follow_area !== area && !seen.includes(r.follow_area)) {
      const t = this._decOf(d, r.follow_area, [...seen, area]);
      return { kind: "follow", id: t.id ? `area:${area}` : null, label: `follows ${this._areaName(r.follow_area)}`, name };
    }
    return { kind: "none", id: null, label: r.mode ? "not decided yet · set by hand" : "nothing decides it · set by hand", name };
  }

  /** The deciders the floor sections edit. Before areas are saved: the old rooms. With areas: each
   * decider's loops, order and most open (stored on each of its areas, so they survive a change of decider). */
  _roomView(d) {
    if (!Object.values(d.loops).some((l) => (l.areas || []).length) || !this._areaMode()) return d;
    const decs = {};
    for (const l of Object.values(d.loops).sort((a, b) => a.n - b.n)) {
      for (const a of l.areas || []) {
        const x = this._decOf(d, a);
        if (!x.id) continue;
        const e = decs[x.id] ??= { id: x.id, name: x.name, kind: x.kind, order: [], areas: [], loopsOf: [] };
        if (!e.loopsOf.includes(l.n)) e.loopsOf.push(l.n);
        if (!e.areas.includes(a)) e.areas.push(a);
      }
    }
    for (const e of Object.values(decs)) {
      const src = e.areas.map((a) => d.area_settings?.[a]).find((x) => x?.order?.length);
      const prev = src?.order || [];
      e.order = [...prev.filter((m) => e.loopsOf.includes(m)), ...e.loopsOf.filter((m) => !prev.includes(m))];
      e.most_open = ["follow", "keep_warm"].includes(e.kind) ? e.order.length : Math.min(Math.max(src?.most_open || 1, 1), e.order.length);
    }
    const loops = Object.fromEntries(Object.entries(d.loops).map(([n, l]) => [n, {
      ...l, rooms: [...new Set((l.areas || []).map((a) => this._decOf(d, a).id).filter(Boolean))],
    }]));
    return { ...d, loops, rooms: decs, areas: true };
  }

  _decSet(rid, patch) {
    const d = this._draft, e = this._roomView(d).rooms[rid];
    if (!e) return;
    const order = patch.order || e.order;
    for (const a of e.areas) {
      d.area_settings[a] = { ...(d.area_settings[a] || {}), order: [...order], most_open: patch.most_open ?? e.most_open };
    }
  }

  _decOrder(rid, i, dir) {
    const e = this._roomView(this._draft).rooms[rid];
    if (!e) return;
    const order = [...e.order], b = i + dir;
    if (b < 0 || b >= order.length) return;
    [order[i], order[b]] = [order[b], order[i]];
    this._decSet(rid, { order });
    this._render();
  }

  /** Rows for the window and floor sections: old rooms, or with areas, every heated area. */
  _floorItems(d, view) {
    if (!view.areas) {
      return Object.values(d.rooms).filter((r) => r.order.length).map((r) => ({ ...r, path: `rooms.${r.id}` }));
    }
    const out = [];
    for (const l of Object.values(d.loops).sort((a, b) => a.n - b.n)) {
      for (const a of l.areas || []) {
        let item = out.find((x) => x.id === a);
        if (!item) {
          const f = d.area_settings?.[a] || {};
          const name = this._areaName(a);
          item = { id: a, name, order: [], path: `area_settings.${a}`, floor_sensor: f.floor_sensor || null,
            window_sensor: f.window_sensor || null, surface_max: f.surface_max ?? (/bath/i.test(name) ? 29 : 27) };
          out.push(item);
        }
        item.order.push(l.n);
      }
    }
    return out;
  }

  _decidedBy(d, l, live) {
    const groups = new Map();
    for (const a of l.areas || []) {
      const dec = this._decOf(d, a);
      if (!groups.has(dec.label)) groups.set(dec.label, { dec, names: [] });
      groups.get(dec.label).names.push(this._areaName(a));
    }
    if (!groups.size) {
      const old = live?.rooms?.length ? `its old ${live.rooms.length === 1 ? "room" : "rooms"} until it gets areas: ${live.rooms.map((r) => r.name).join(", ")}` : "nothing · set by hand";
      return `<div class="dlist"><span>${esc(old)}</span></div>`;
    }
    const fallbacks = (l.areas || []).filter((a) => this._areaById(a)?.room && d.area_rules?.[a]?.mode).map((a) => {
      const r = d.area_rules[a];
      const what = r.mode === "sensor" ? "own sensor" : r.mode === "keep_warm" ? "kept warm all season" : `follows ${this._areaName(r.follow_area)}`;
      return `<div><span>if ${esc(this._areaName(a))} leaves Room Thermostat: ${esc(what)}</span></div>`;
    }).join("");
    return `<div class="dlist">${[...groups.values()].map(({ dec, names }) =>
      `<div><b>${esc(names.join(" + "))}</b> <span${dec.kind === "none" ? ' class="none"' : ""}>· ${esc(dec.label)}</span></div>`).join("")}${fallbacks}</div>`;
  }

  _loopsSection(d, loops, liveLoops) {
    const typeInfo = this._info("s-type", "Normally open or normally closed", "A normally open (NO) actuator lets water through when it has no power and needs power to close. A normally closed (NC) one is the reverse. After a power cut every normally open loop opens, which is safe because the mixing valve still limits the water. The page always shows the valve, not the relay.");
    const migrating = this._migrating && !this._areaMode();
    const pendingSug = Object.keys(this._sug || {}).length > 0;
    const was = this._areaInfo?.suggested?.was || {};
    const rows = loops.map((l) => {
      const live = liveLoops[l.n];
      const editing = this._s.editLoop === l.n;
      const shown = this._shownAreas(l);
      const sug = this._sug?.[String(l.n)];
      const areasText = (l.areas || []).map((a) => this._areaName(a)).join(", ")
        || (sug ? `No area yet · suggested: ${[...sug].map((a) => this._areaName(a)).join(", ")}` : "No area yet");
      if (migrating && !editing) {
        const before = was[String(l.n)] || [];
        return `<div class="exrow"><div class="lname"><div class="nm">${esc(fullName(l))}</div><div class="small">${before.length ? "was " + esc(before.map((n) => `“${n}”`).join(", ")) : "no room before"}</div></div>
          ${this._ac(`loop:${l.n}`, shown, { sug, aria: `Areas loop ${l.n} heats` })}
          <button class="btn sm quiet" data-act="edit-loop" data-v="${l.n}" aria-expanded="false">Edit</button></div>`;
      }
      const vnow = live ? `${VALVE_PILL[live.valve]?.[0] || "Unknown"} · relay ${live.valve === "unknown" ? "?" : (live.valve === "open" || live.valve === "opening") === (l.valve_type === "nc") ? "on" : "off"}` : "—";
      const row = `<div class="lsrow ar${editing ? " editing" : ""}"><span class="idx">${l.n}</span>
        <div class="lname"><div class="nm">${esc(fullName(l))}</div><div class="small">${esc(areasText)}</div></div>
        ${this._decidedBy(d, l, live)}
        <span class="vcell small">${dropIcon(live?.valve)}${esc(vnow)}</span>
        <button class="btn sm quiet" data-act="edit-loop" data-v="${l.n}" aria-expanded="${editing}">${editing ? "Close" : "Edit"}</button></div>`;
      if (!editing) return row;
      const rp = this._pickBox(`relay${l.n}`, `loops.${l.n}.relay`, l.relay, "relay", { placeholder: "Choose the relay" });
      const err = this._fieldErrFor(`loops.${l.n}.areas`);
      const erow = (label, body, field = "") => `<div class="erow"${field ? ` data-field="${field}"` : ""}><span class="el">${label}</span><div class="ebody">${body}</div></div>`;
      const allRt = shown.length && shown.every((a) => this._areaById(a)?.room);
      const anyOpen = shown.some((a) => !this._areaById(a)?.room || this._s.fbOpen?.[a]);
      const areaHead = shown.length ? `<div class="arules"><div class="arhead"><div>How each area opens the loop</div><div class="small">${allRt ? "Room Thermostat decides. The rules here are only a backup for when an area leaves it." : "The loop opens while any of its areas is below its target."}</div></div>
          ${anyOpen ? `<div class="argrid ahead"><span>Area</span><span>How it’s decided</span><span>Sensor or area</span><span>Opens below</span></div>` : ""}${shown.map((a) => this._ruleRow(d, a, l.n)).join("")}</div>` : "";
      return row + `<div class="leditor">
        ${erow("Name", `<div class="ewide">${this._text(`loops.${l.n}.name`, l.name, `Loop ${l.n} name`)}</div><div class="small">Shown everywhere as "${esc(fullName(l))}": on Now, in the history and in the logbook.</div>`)}
        ${erow(`<span class="codeline">Valve type${typeInfo}</span>`, `<div class="seg" role="group" aria-label="Valve type">${[["no", "Normally open"], ["nc", "Normally closed"]].map(([k, label]) => `<button class="${l.valve_type === k ? "on" : ""}" data-act="vtype" data-v="${l.n}:${k}">${label}</button>`).join("")}</div><div class="small">Normally open valves draw power to close.</div>`)}
        ${erow("Relay", `<div class="ewide">${rp.box}</div>${rp.panel}<div class="small">The switch that opens and closes this loop.</div>`)}
        ${erow("Always open in the heating season", `${this._tog(`loops.${l.n}.always_open`, !!l.always_open, "Always open in the heating season")}<div class="small">${l.always_open
          ? `Open whatever the room asks. Closes only for the supply guard, the surface limit, an open window, the season's end, or the room more than ${this._num("settings.always_margin", d.settings.always_margin, { step: 0.1, min: 0.1, max: 3, unit: "°C", aria: "Always-open loops close when the room is over its target by" })} over target (the same for every always-open loop). Not counted in most loops open at once.`
          : "Off: the room opens and closes it. On: it stays open all season, for example along a cold window."}</div>`, `loops.${l.n}.always_open`)}
        ${erow("Heats", `${this._ac(`loop:${l.n}`, shown, { sug, aria: "Areas this loop heats" })}${ferrHtml(err)}
          <span class="small">Areas come from Home Assistant. <button class="lnk quiet" data-act="ha-areas">Missing one? Add it in Home Assistant.</button></span>`, `loops.${l.n}.areas`)}
        ${areaHead}
        <div class="leditfoot"><span class="spacer"></span><button class="btn sm primary" data-act="edit-loop" data-v="${l.n}">Done</button></div></div>`;
    }).join("");
    const unmatched = migrating ? (this._unmatched || []).map((u) => `<div class="exrow warnrow"><div class="lname"><div class="nm">“${esc(u.name)}”</div><div class="small">old room · ${u.loops.length ? (u.loops.length === 1 ? "loop " : "loops ") + u.loops.join(", ") : "on no loop"}</div></div>
      ${this._ac(`um:${u.id}`, [], { ph: "no area · pick one or remove", aria: `Area for ${u.name}`, showWho: false })}
      <button class="btn sm dangerq" data-act="um-rm" data-v="${esc(u.id)}">Remove</button></div>`).join("") : "";
    const use = pendingSug ? `<div class="row tall wrapsm sugbar"><div class="grow small">Suggested areas are dashed: nothing changes for a loop until you use them and press Save. Until then it runs on its old rooms.</div><button class="btn sm" data-act="use-sug">Use suggested areas</button></div>` : "";
    const head = migrating ? "" : `<div class="lshead ar"><span>#</span><span>Loop · areas</span><span>Decided by</span><span>Valve now</span><span></span></div>`;
    const est = migrating ? "— areas suggested from your old room names · check them and press Save" : "— tap Edit to change a loop's name, valve, areas and flow";
    return `<section><div class="sl">Loops <span class="est">${est}</span></div><div class="band">${use}${head}${rows}${unmatched}</div></section>`;
  }

  _ruleRow(d, a, n = null) {
    const name = this._areaName(a), r = this._ruleOf(d, a), room = this._areaById(a)?.room;
    // Room Thermostat decides this area: its rule is only a backup, so it stays folded to one line
    // until asked for (or until it has a problem to show).
    if (room && !this._s.fbOpen?.[a] && !this._fieldErrFor(`area_rules.${a}.mode`) && !this._fieldErrFor(`area_rules.${a}.sensor`)
        && !this._fieldErrFor(`area_rules.${a}.follow_area`)) {
      const sensorName = (id) => this._hass?.states?.[id]?.attributes?.friendly_name || id;
      const backup = r.mode === "sensor" ? `its own sensor, ${r.sensor ? sensorName(r.sensor) : "none chosen"} · opens below ${r.target ?? 21} °C`
        : r.mode === "follow" ? `follows ${this._areaName(r.follow_area)}`
          : r.mode === "keep_warm" ? "kept warm all season" : "nothing · the loop stays as you set it";
      const others = n == null ? [] : Object.values(d.loops || {}).filter((l) => l.n !== n && (l.areas || []).includes(a)).map((l) => l.n).sort((x, y) => x - y);
      const same = others.length ? ` · the same on ${others.length === 1 ? "loop" : "loops"} ${others.join(", ").replace(/, (\d+)$/, " and $1")}` : "";
      return `<div class="arfold"><div class="grow"><div>${esc(name)} <span class="small">· decided by Room Thermostat</span></div>
        <div class="small">Backup, used only if ${esc(name)} leaves Room Thermostat: ${esc(backup)}${same}</div></div>
        <button class="btn sm quiet" data-act="fb-open" data-v="${esc(a)}" aria-expanded="false">Change</button></div>`;
    }
    const modes = [["sensor", "Its own sensor"], ["follow", "Follows another area"], ["keep_warm", "Keep warm all season"]];
    const how = this._dd(`rm:${a}`, modes, r.mode || null, { aria: `How ${name} is decided`, placeholder: "Not decided", field: `area_rules.${a}.mode` });
    let what = "", target = `<span class="small">—</span>`, field = `area_rules.${a}.mode`;
    if (r.mode === "sensor") {
      field = `area_rules.${a}.sensor`;
      const mine = this._areaById(a)?.sensors || [];
      const chip = (id) => this._ownTemp(id) ? "the device’s own temperature, not the room" : "";
      const p = this._pickBox(`rs:${a}`, field, r.sensor || null, "temp", { first: mine, tag: chip, warnTag: true,
        placeholder: mine.length ? "Choose a sensor" : `No sensor in ${name} · choose one` });
      what = `${p.box}${p.note ? `<span class="small arwarn">⚠ The device’s own temperature, not the room. Pick a room sensor when you have one.</span>` : ""}${p.panel}`;
      target = this._num(`area_rules.${a}.target`, r.target ?? 21, { step: 0.5, min: 10, max: 30, unit: "°C", aria: `${name} target` });
    } else if (r.mode === "follow") {
      field = `area_rules.${a}.follow_area`;
      const opts = this._areaList().filter((x) => x.id !== a).map((x) => [x.id, x.name]);
      what = this._dd(`rf:${a}`, opts, r.follow_area || null, { aria: "Area to follow", placeholder: "Choose an area", field });
      target = `<span class="small">${r.follow_area ? `${esc(this._areaName(r.follow_area))}’s` : "—"}</span>`;
    } else if (r.mode === "keep_warm") {
      what = `<span class="small">Open whenever the heating season is on.</span>`;
    } else {
      what = `<span class="small">${room ? "Nothing then: the loop stays as you set it." : "Not decided yet: the loop stays as you set it."}</span>`;
    }
    const others = n == null ? [] : Object.values(d.loops || {}).filter((l) => l.n !== n && (l.areas || []).includes(a)).map((l) => l.n).sort((x, y) => x - y);
    const notes = [
      others.length ? `${esc(name)} is also heated by ${others.length === 1 ? "loop" : "loops"} ${others.join(", ").replace(/, (\d+)$/, " and $1")}. This rule is the same on all of them.` : "",
      room ? `${esc(name)} is in a Room Thermostat room, which decides it. This rule is used only once it is no longer in one. If Room Thermostat itself stops, the loop behaves as today: with no news for 10 min it counts as no demand and closes.` : "",
    ].filter(Boolean);
    return `<div class="argrid${room ? " fallback" : ""}">
      <span class="arname">${esc(name)}${room ? `<small>if it leaves Room Thermostat</small><button class="btn sm quiet arhide" data-act="fb-open" data-v="${esc(a)}" aria-expanded="true">Hide</button>` : ""}</span>
      <div class="arcell"><span class="ark">How it’s decided</span>${how}</div>
      <div class="arcell arwhat"><span class="ark">${r.mode === "follow" ? "Follows" : r.mode === "sensor" ? "Sensor" : ""}</span>${what}</div>
      <div class="arcell artarget"><span class="ark">Opens below</span>${target}</div>
      ${notes.length || this._fieldErrFor(field) ? `<div class="arnotes">${notes.map((x) => `<span class="small">${x}</span>`).join("")}${ferrHtml(this._fieldErrFor(field))}</div>` : ""}
    </div>`;
  }

  /** A switch's or plug's temperature of its own electronics: Home Assistant marks those diagnostic. */
  _ownTemp(id) {
    return this._hass?.entities?.[id]?.entity_category === "diagnostic";
  }

  _ruleMode(a, mode) {
    this._touchArea(a);
    const d = this._draft;
    d.area_rules ??= {};
    const r = d.area_rules[a] || {};
    if (mode === "sensor") d.area_rules[a] = { mode, sensor: r.sensor || this._areaById(a)?.sensors?.[0] || null, target: r.target ?? 21 };
    else if (mode === "follow") d.area_rules[a] = { mode, follow_area: r.follow_area || null };
    else d.area_rules[a] = { mode };
    if (this._fieldErr?.field?.startsWith(`area_rules.${a}.`)) this._fieldErr = null;
    this._render();
  }

  // The areas autocomplete: tokens, then typing filters Home Assistant's areas in a dropdown.
  _acSel(key) {
    if (!key.startsWith("loop:")) return [];
    const l = this._draft?.loops?.[key.slice(5)];
    return l ? this._shownAreas(l) : [];
  }

  _acOpts(key) {
    const sel = this._acSel(key), q = (this._s.acq || "").trim().toLowerCase();
    return this._areaList().filter((a) => !sel.includes(a.id) && (!q || a.name.toLowerCase().includes(q)));
  }

  _ac(key, sel, { sug = null, ph = "Type to find an area…", aria = "", showWho = true } = {}) {
    const open = this._s.acOpen === key;
    const q = open ? this._s.acq || "" : "";
    const toks = sel.map((a) => {
      const name = this._areaName(a), s = !!sug?.has(a);
      return `<span class="tok${s ? " sug" : ""}"><span class="tt"><span class="tn">${esc(name)}${s ? '<span class="sugtag"> · suggested</span>' : ""}</span>${
        showWho ? `<span class="tw">${esc(this._who(a))}</span>` : ""}</span><button type="button" class="tx" data-act="ac-rm" data-v="${esc(key)}|${esc(a)}" aria-label="Remove ${esc(name)}">×</button></span>`;
    }).join("");
    let menu = "";
    if (open) {
      const opts = this._acOpts(key), hi = Math.min(this._s.acHi || 0, Math.max(opts.length - 1, 0));
      const mark = (name) => {
        const i = q ? name.toLowerCase().indexOf(q.trim().toLowerCase()) : -1;
        return i < 0 ? esc(name) : `${esc(name.slice(0, i))}<b>${esc(name.slice(i, i + q.trim().length))}</b>${esc(name.slice(i + q.trim().length))}`;
      };
      menu = `<div class="dd-scrim" data-act="ac-close"></div><div class="ac-menu" role="listbox">${opts.length ? opts.map((o, i) =>
        `<button type="button" class="ac-opt${i === hi ? " hi" : ""}" role="option" aria-selected="${i === hi}" data-act="ac-pick" data-v="${esc(key)}|${esc(o.id)}"><span>${mark(o.name)}</span><span class="meta">${showWho ? esc(this._who(o.id)) : ""}</span></button>`).join("")
        : `<div class="ac-none">${q ? `No area called “${esc(q)}”.` : "Every area is picked already."}</div>`}<div class="ac-foot">Areas come from Home Assistant. Missing one? Add it in Home Assistant.</div></div>`;
    }
    return `<div class="ac${open ? " open" : ""}"><div class="ac-box">${toks}<input type="text" data-ac="${esc(key)}" value="${esc(q)}" placeholder="${esc(sel.length ? "Add an area…" : ph)}" aria-label="${esc(aria)}" aria-expanded="${open}" autocomplete="off"></div>${menu}</div>`;
  }

  _acFocus(key) {
    requestAnimationFrame(() => this._root.querySelector(`[data-ac="${CSS.escape(key)}"]`)?.focus());
  }

  _acPick(key, id) {
    const d = this._draft;
    if (key.startsWith("loop:")) {
      const n = key.slice(5);
      this._materialize(n);
      const l = d.loops[n];
      if (!l.areas.includes(id)) l.areas = [...l.areas, id];
      if (this._fieldErr?.field === `loops.${n}.areas`) this._fieldErr = null;
    } else if (key.startsWith("um:")) {
      const u = (this._unmatched || []).find((x) => x.id === key.slice(3));
      for (const n of u?.loops || []) {
        this._materialize(String(n));
        const l = d.loops[String(n)];
        if (l && !l.areas.includes(id)) l.areas = [...l.areas, id];
      }
      this._unmatched = (this._unmatched || []).filter((x) => x !== u);
      this._s.acOpen = null;
    }
    this._s.acq = "";
    this._s.acHi = 0;
    this._render();
    if (this._s.acOpen === key) this._acFocus(key);
  }

  _acRemove(key, id) {
    if (!key.startsWith("loop:")) return;
    const n = key.slice(5);
    this._materialize(n);
    const l = this._draft.loops[n];
    l.areas = l.areas.filter((a) => a !== id);
    this._render();
  }

  _acKey(e) {
    if (e.target?.dataset?.act === "why" && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); this._click(e); return; }
    const key = e.target?.dataset?.ac;
    if (!key) return;
    const opts = this._acOpts(key);
    if (e.key === "Escape") { e.preventDefault(); this._set({ acOpen: null, acq: "" }); e.target.blur(); }
    else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      this._s.acOpen = key;
      this._s.acHi = Math.max(0, Math.min(opts.length - 1, (this._s.acHi || 0) + (e.key === "ArrowDown" ? 1 : -1)));
      this._render();
    } else if (e.key === "Enter") {
      e.preventDefault();
      const o = opts[Math.min(this._s.acHi || 0, opts.length - 1)];
      if (o) this._acPick(key, o.id);
    } else if (e.key === "Backspace" && !e.target.value) {
      const sel = this._acSel(key);
      if (sel.length) this._acRemove(key, sel.at(-1));
    }
  }

  /** Rooms with several loops, with areas: each decider's order and most open, stored on its areas. */
  _multiAreasSection(view, d, liveLoops, liveRooms) {
    const s = d.settings;
    const multi = Object.values(view.rooms).filter((r) => r.order.length > 1 && !["follow", "keep_warm"].includes(r.kind));
    if (!multi.length) return "";
    const orderInfo = this._info("s-order", "Loop order", `In a room with several loops, the loops open in this order. Only the first ones (up to "most loops open at once") open at first; the next is added only if the room stays more than ${s.add_below} °C below target for ${Math.round(s.add_after_s / 3600)} h. A big room then doesn't overheat because all its loops opened together.`);
    const rotInfo = this._info("s-rot", "Rotate leading loops daily", "Off: the same loops always lead, so the rest of the floor warms less often. On: once a day the order shifts by one, so every part of the floor gets its turn. Leave it off unless one area feels cold underfoot.");
    return `<section><div class="sl">Rooms with several loops</div>${multi.map((r) => {
      const live = liveRooms[r.id];
      const openNow = r.order.filter((n) => ["open", "opening"].includes(liveLoops[n]?.valve)).length;
      return `<div class="band"><div class="row tall"><span class="lidx idx">${Math.min(...r.order)}–${Math.max(...r.order)}</span><div class="grow"><div>${esc(r.name)}</div><div class="sub">${esc(r.areas.map((a) => this._areaName(a)).join(", "))} · ${openNow} of ${r.order.length} open now</div></div><span>${live ? this._roomCell(live) : ""}</span></div>
        <div class="row"><div class="grow small codeline">Loop order${orderInfo}</div></div>
        ${r.order.map((n, i) => `<div class="orow"><span class="idx">${i + 1}</span><div>${esc(fullName(d.loops[String(n)]))}${this._orderRole(d, r, n)}</div>
          <span class="ord"><button class="btn sm${i === 0 ? " off" : ""}" data-act="order" data-v="dec|${esc(r.id)}|${i}|-1" aria-label="Move up" ${i === 0 ? "disabled" : ""}>↑</button><button class="btn sm${i === r.order.length - 1 ? " off" : ""}" data-act="order" data-v="dec|${esc(r.id)}|${i}|1" aria-label="Move down" ${i === r.order.length - 1 ? "disabled" : ""}>↓</button></span></div>`).join("")}
        <div class="row tall formrow"><div class="form2"><div><div class="lbl">Most loops open at once</div>${this._num(`dec.${r.id}.most_open`, r.most_open, { min: 1, max: Math.max(1, this._ownLoops(d, r)), unit: `of ${this._ownLoops(d, r)}${this._ownLoops(d, r) < r.order.length ? " (always-open loops not counted)" : ""}`, aria: "Most loops open at once" })}</div>
          <div><div class="lbl">Add the next loop when the room stays below target by</div><span class="inpu">${this._num("settings.add_below", s.add_below, { step: 0.1, min: 0.1, max: 5, unit: "°C for", aria: "Degrees below target" })}${this._num("settings.add_after_s", s.add_after_s, { scale: 3600, step: 0.5, min: 0.5, max: 12, unit: "h", aria: "Hours" })}</span><div class="small">Extra loops close again first, in reverse order, once the room recovers.</div></div></div></div>
        ${this._appliedLine(r.order)}<div class="row"><div class="grow"><div class="codeline">Rotate leading loops daily${rotInfo}</div><div class="sub">${s.rotate ? "On: the order shifts by one each night." : "Off by default. The same loops lead every day."}</div></div>${this._tog("settings.rotate", s.rotate, "Rotate leading loops daily")}</div></div>`;
    }).join("")}</section>`;
  }

  _multiRoomsSection(d, data, liveLoops, liveRooms) {
    const rk = "rooms";
    const s = d.settings, rooms = liveRooms, loops = Object.values(d.loops).sort((a, b) => a.n - b.n);
    const sec = [];
    const multi = Object.values(d.rooms).filter((r) => r.order.length > 1);
    if (multi.length) {
      const orderInfo = this._info("s-order", "Loop order", `In a room with several loops, the loops open in this order. Only the first ones (up to "most loops open at once") open at first; the next is added only if the room stays more than ${s.add_below} °C below target for ${Math.round(s.add_after_s / 3600)} h. A big room then doesn't overheat because all its loops opened together.`);
      const rotInfo = this._info("s-rot", "Rotate leading loops daily", "Off: the same loops always lead, so the rest of the floor warms less often. On: once a day the order shifts by one, so every part of the floor gets its turn. Leave it off unless one area feels cold underfoot.");
      sec.push(`<section><div class="sl">Rooms with several loops</div>${multi.map((r) => {
        const live = rooms[r.id];
        const openNow = r.order.filter((n) => ["open", "opening"].includes(liveLoops[n]?.valve)).length;
        return `<div class="band"><div class="row tall"><span class="lidx idx">${Math.min(...r.order)}–${Math.max(...r.order)}</span><div class="grow"><div>${esc(r.name)}</div><div class="sub">${openNow} of ${r.order.length} open now</div></div><span>${live ? this._roomCell(live) : ""}</span></div>
          <div class="row"><div class="grow small codeline">Loop order${orderInfo}</div></div>
          ${r.order.map((n, i) => `<div class="orow"><span class="idx">${i + 1}</span><div>${esc(fullName(d.loops[String(n)]))}${this._orderRole(d, r, n)}</div>
            <span class="ord"><button class="btn sm${i === 0 ? " off" : ""}" data-act="order" data-v="${rk}|${esc(r.id)}|${i}|-1" aria-label="Move up" ${i === 0 ? "disabled" : ""}>↑</button><button class="btn sm${i === r.order.length - 1 ? " off" : ""}" data-act="order" data-v="${rk}|${esc(r.id)}|${i}|1" aria-label="Move down" ${i === r.order.length - 1 ? "disabled" : ""}>↓</button></span></div>`).join("")}
          <div class="row tall formrow"><div class="form2"><div><div class="lbl">Most loops open at once</div>${this._num(`${rk}.${r.id}.most_open`, r.most_open, { min: 1, max: Math.max(1, this._ownLoops(d, r)), unit: `of ${this._ownLoops(d, r)}${this._ownLoops(d, r) < r.order.length ? " (always-open loops not counted)" : ""}`, aria: "Most loops open at once" })}</div>
            <div><div class="lbl">Add the next loop when the room stays below target by</div><span class="inpu">${this._num("settings.add_below", s.add_below, { step: 0.1, min: 0.1, max: 5, unit: "°C for", aria: "Degrees below target" })}${this._num("settings.add_after_s", s.add_after_s, { scale: 3600, step: 0.5, min: 0.5, max: 12, unit: "h", aria: "Hours" })}</span><div class="small">Extra loops close again first, in reverse order, once the room recovers.</div></div></div></div>
          ${this._appliedLine(r.order)}<div class="row"><div class="grow"><div class="codeline">Rotate leading loops daily${rotInfo}</div><div class="sub">${s.rotate ? "On: the order shifts by one each night." : "Off by default. The same loops lead every day."}</div></div>${this._tog("settings.rotate", s.rotate, "Rotate leading loops daily")}</div></div>`;
      }).join("")}</section>`);
    }

    return sec.join("");
  }

  _sharedSection(d, data, liveLoops, liveRooms) {
    const s = d.settings, rooms = liveRooms, loops = Object.values(d.loops).sort((a, b) => a.n - b.n);
    const sec = [];
    const shared = loops.filter((l) => l.rooms.length > 1);
    if (shared.length) {
      sec.push(`<section><div class="sl">Shared loops <span class="est">— loops that heat several rooms</span></div>${shared.map((l) => {
        const sh = d.shared[String(l.n)] || { roles: "automatic", margin: 1.5 };
        const live = data?.shared?.[String(l.n)];
        const roomRows = l.rooms.map((rid) => {
          const r = rooms[rid] || { name: d.rooms[rid]?.name || rid };
          const role = live?.opener === rid ? ["Opens", "status open"] : live?.closer === rid ? ["Closes", "status waiting"] : null;
          return `<div class="srow"><span></span><div>${esc(r.name)}</div><span class="val">${r.temperature != null ? this._roomCell(r) : '<span class="small">no sensor</span>'}</span><span class="rolec">${role ? `<span class="${role[1]}">${role[0]}</span>` : "—"}</span></div>`;
        }).join("");
        const pick = (field, label, value) => `<div><div class="lbl">${label}</div><select class="inp" data-field="shared.${l.n}.${field}">${l.rooms.map((rid) =>
          `<option value="${esc(rid)}"${value === rid ? " selected" : ""}>${esc(rooms[rid]?.name || rid)}</option>`).join("")}</select></div>`;
        return `<div class="band"><div class="row tall"><span class="lidx idx">${l.n}</span><div class="grow"><div>${esc(l.rooms.map((rid) => rooms[rid]?.name || rid).join(" · "))}</div><div class="sub">${esc(live?.why || "")}</div></div>${
          liveLoops[l.n] ? `<span class="${VALVE_PILL[liveLoops[l.n].valve][1]}">${VALVE_PILL[liveLoops[l.n].valve][0]}</span>` : ""}</div>${roomRows}
          <div class="row tall formrow"><div class="form2"><div><div class="lbl">Who opens and closes loop ${l.n}</div><div class="seg" role="group">${[["automatic", "Automatic"], ["chosen", "Choose"]].map(([k, label]) =>
            `<button class="${sh.roles === k ? "on" : ""}" data-act="roles" data-v="${l.n}:${k}">${label}</button>`).join("")}</div>
            <div class="small">${sh.roles === "chosen" ? "You pick the rooms. The loop opens while the first is below its target and closes when the second reaches its own." : "The coldest room opens the loop and the warmest can close it. Roles move by themselves."}</div></div>
            <div><div class="lbl">Close early when any room is over its target by</div>${this._num(`shared.${l.n}.margin`, sh.margin, { step: 0.1, min: 0.1, max: 5, unit: "°C", aria: "Close-early margin" })}<div class="small">Keeps the warmest room from overheating while the coldest one catches up.</div></div>
            ${sh.roles === "chosen" ? pick("opener", "Room that opens the loop", sh.opener) + pick("closer", "Room that closes the loop", sh.closer) : ""}</div></div></div>`;
      }).join("")}</section>`);
    }

    return sec.join("");
  }

  // ---- History: one range and comparison for every chart, each chart the Chart kit's ----------------

  _hxToolbar() {
    return `<div class="toolbar hxbar">${this._pk.bar("hx", this._pkCfg("hx"))}</div>`;
  }

  /** When each loop was open: one lane per loop, grouped by room; the earlier period as a faint strip under it. */
  _tlChart(h, label) {
    const P = UnderfloorHeatingPage;
    const cfg = this._settings;
    const loops = Object.values(cfg.loops).sort((a, b) => a.n - b.n);
    const shift = label && h.base_timeline ? h.start_t - h.base_start_t : 0;
    const base = label && h.base_timeline ? Object.fromEntries(Object.entries(h.base_timeline).map(([n, sp]) => [n, sp.map(([a, b]) => [a + shift, b + shift])])) : null;
    const spans = (n) => h.timeline[String(n)] || [];
    const isOpen = (sp, t) => (sp || []).some(([a, b]) => t >= a && t < b);
    const hours = (sp, w) => (sp || []).reduce((s, [a, b]) => s + Math.max(0, Math.min(b, w.t1) - Math.max(a, w.t0)), 0) / 3600;
    const rooms = Object.values(this._cfgRooms()).filter((r) => r.order.length > 1);
    const inGroup = new Set(rooms.flatMap((r) => r.order));
    const groups = rooms.map((r) => [`${r.name} · up to ${r.most_open} at once`, r.order.map((n) => cfg.loops[String(n)]).filter(Boolean)]);
    const rest = loops.filter((l) => !inGroup.has(l.n));
    if (rest.length) groups.push([rooms.length ? "Shared and single loops" : "", rest]);
    const lane = (l, w) => `<div class="ck-lane"><span class="ln" title="${esc(fullName(l))}"><span class="lf">${esc(fullName(l))}</span><span class="ls">L${l.n}</span></span><svg viewBox="0 0 1000 12" preserveAspectRatio="none" aria-hidden="true">${
      P._lane(spans(l.n), w, "var(--c-return)", base ? "top" : "all")}${base ? P._lane(base[String(l.n)], w, "var(--muted)", "was") : ""}</svg></div>`;
    return this._ck.html("tl", {
      start: h.start_t, end: h.end_t, min: Math.min(3 * 3600, h.end_t - h.start_t), cls: "tlk",
      summary: (w) => {
        const shown = loops.filter((l) => !w.hidden.has(String(l.n)));
        if (!shown.length) return "";
        return `Open over what is shown: ${shown.map((l) => `${l.n} · ${f1(hours(spans(l.n), w))} h`).join(", ")}`;
      },
      latest: " · latest",
      readout: (t, w) => ({
        t, time: P._when(t),
        vals: loops.filter((l) => !w.hidden.has(String(l.n))).map((l) => {
          const open = isOpen(spans(l.n), t);
          return { k: fullName(l), v: open ? "open" : "closed", was: base ? (isOpen(base[String(l.n)], t) ? "open" : "closed") : null, swc: "sw box", sw: `background:${open ? "var(--c-return)" : "var(--raised)"}` };
        }),
        tail: base ? `was = ${P._when(t - shift)}` : "",
      }),
      snapLabel: (t) => P._when(t),
      panels: (w) => groups.map(([title, ls]) => {
        const shown = ls.filter((l) => !w.hidden.has(String(l.n)));
        return shown.length ? `${title ? `<div class="ck-pt">${esc(title)}</div>` : ""}<div class="ck-lanes">${shown.map((l) => lane(l, w)).join("")}</div>` : "";
      }).join("") || `<div class="ck-p" style="height:60px"><div class="ck-empty">Every loop is hidden. Turn one on below.</div></div>`,
      legend: loops.map((l) => ({ id: String(l.n), label: fullName(l), swc: "sw box", sw: "background:var(--c-return)" })),
      extras: base ? `<span class="small lgk"><i class="sw tint"></i>thin strip: ${esc(label)}</span>` : "",
    });
  }

  /** Supply and return after the mixing valve, the pump under them; the earlier period as faint lines. */
  _maniChart(hc, label) {
    const P = UnderfloorHeatingPage;
    const cur = P._dense(hc, ["sup", "ret"]);
    const c = label && hc.compare ? hc.compare : null;
    const shift = c ? hc.start - c.start : 0;
    const was = c ? P._dense(c, ["sup", "ret"], shift) : null;
    const pumpOn = this._hasPump();
    const half = cur.S / 2;
    const val = (pts, t) => ChartKit.at(pts, t, half * 1.01)?.[1] ?? null;
    const T = (x) => (typeof x === "number" ? `${f1(x)} °C` : "—");
    const runs = (d, t) => d.pump.some(([a, b]) => t >= a && t < b);
    const colour = { sup: "var(--c-flow)", ret: "var(--c-return)" };
    const H = 180;
    return this._ck.html("mani", {
      start: hc.start, end: hc.end, min: Math.min(Math.max(3600, 30 * cur.S), hc.end - hc.start),
      summary: (w) => {
        const s = ChartKit.seen(cur.pts.sup, w), r = ChartKit.seen(cur.pts.ret, w);
        if (!s.length && !r.length) return "No readings recorded here. Home Assistant keeps raw readings for its recorder's retention, about 10–30 days.";
        const rng = (xs) => `${f1(Math.min(...xs))}–${f1(Math.max(...xs))} °C`;
        const pumpH = pumpOn ? cur.pump.reduce((a, [x, y]) => a + Math.max(0, Math.min(y, w.t1) - Math.max(x, w.t0)), 0) / 3600 : null;
        return [s.length ? `Supply ${rng(s)}` : null, r.length ? `return ${rng(r)}` : null, pumpH != null ? `pump on ${f1(pumpH)} h` : null,
          cur.S > 60 ? `one point every ${cur.S / 60} min` : null].filter(Boolean).join(" · ");
      },
      latest: " · latest",
      readout: (t, w) => {
        const at = (ChartKit.at(cur.pts.sup, t) || [t])[0];
        const vals = ["sup", "ret"].filter((k) => !w.hidden.has(k)).map((k) => ({ k: k === "sup" ? "Supply" : "Return", v: T(val(cur.pts[k], at)),
          was: was ? T(val(was.pts[k], at)).replace(" °C", "") : null, swc: "sw", sw: `background:${colour[k]}` }));
        if (pumpOn && !w.hidden.has("pump")) vals.push({ k: "Pump", v: runs(cur, at) ? "on" : "off", was: was ? (runs(was, at) ? "on" : "off") : null, swc: "sw box", sw: "background:var(--c-return)" });
        return { t: at, time: P._when(at - half), vals, tail: was ? `was = ${P._when(at - half - shift)}` : "" };
      },
      snapLabel: (t) => P._when(t),
      panels: (w) => {
        const keys = ["ret", "sup"].filter((k) => !w.hidden.has(k));
        const values = keys.flatMap((k) => [...ChartKit.seen(cur.pts[k], w), ...(was ? ChartKit.seen(was.pts[k], w) : [])]);
        const sc = P._tScale(values, H);
        const faint = was ? keys.map((k) => `<path d="${ChartKit.path(was.pts[k], w, sc.y)}" fill="none" stroke="${colour[k]}" stroke-opacity=".35" stroke-width="1.25" vector-effect="non-scaling-stroke"></path>`).join("") : "";
        const lines = keys.map((k) => `<path d="${ChartKit.path(cur.pts[k], w, sc.y)}" fill="none" stroke="${colour[k]}" stroke-width="1.75" vector-effect="non-scaling-stroke"></path>`).join("");
        const empty = values.length ? "" : `<div class="ck-empty">${keys.length ? "No readings recorded here." : "Both lines are hidden. Turn one on below."}</div>`;
        const pump = pumpOn && !w.hidden.has("pump") ? `<div class="ck-lanes"><div class="ck-lane"><span class="ln" title="Manifold pump on">Pump</span><svg viewBox="0 0 1000 12" preserveAspectRatio="none" aria-hidden="true">${
          P._lane(cur.pump, w, "var(--c-return)", was ? "top" : "all")}${was ? P._lane(was.pump, w, "var(--muted)", "was") : ""}</svg></div></div>` : "";
        return `<div class="ck-p" style="height:${H}px">${ChartKit.ylabs(sc.ticks, P._deg)}
          <svg viewBox="0 0 1000 ${H}" preserveAspectRatio="none" aria-hidden="true">${ChartKit.grid(sc.ticks)}${faint}${lines}</svg>${empty}</div>${pump}`;
      },
      legend: [{ id: "sup", label: "Supply", swc: "sw", sw: `background:${colour.sup}` }, { id: "ret", label: "Return", swc: "sw", sw: `background:${colour.ret}` },
        ...(pumpOn ? [{ id: "pump", label: "Manifold pump on", swc: "sw box", sw: "background:var(--c-return)" }] : [])],
      extras: was ? `<span class="small lgk">faint lines: ${esc(label)}</span>` : "",
    });
  }

  /** A figure a day as bars, the earlier period's day beside each one. */
  _dayChart(key, h, label, { value, unit, title, empty }) {
    const P = UnderfloorHeatingPage;
    const tz = this._tz(), today = this._today();
    const dates = [];
    for (let d = h.range[0]; d <= h.range[1] && dates.length < 400; d = addDays(d, 1)) dates.push(d);
    const mine = Object.fromEntries(h.days.map((d) => [d.date, d]));
    const theirs = label && h.base_range ? Object.fromEntries((h.base_days || []).map((d) => [d.date, d])) : null;
    const D = dates.map((iso, i) => {
      const wasIso = theirs ? addDays(h.base_range[0], i) : null;
      return { iso, t: dayAt(iso, 12, tz), v: mine[iso] ? value(mine[iso]) : null, wasIso, was: wasIso && theirs[wasIso] ? value(theirs[wasIso]) : null };
    });
    const start = dayAt(dates[0], 0, tz), end = dayAt(addDays(dates[dates.length - 1], 1), 0, tz);
    const inWin = (w) => D.filter((d) => d.t >= w.t0 && d.t <= w.t1);
    const pick = (t, w) => { const list = inWin(w); return list.reduce((a, b) => (Math.abs(b.t - t) < Math.abs(a.t - t) ? b : a), list[list.length - 1] || D[D.length - 1]); };
    const fmt = (x) => (typeof x === "number" ? `${f1(x)} ${unit}` : "—");
    const avg = (xs) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : null);
    return this._ck.html(key, {
      start, end, unit: 86400, min: Math.min(2 * 86400, end - start),
      summary: (w) => {
        const W = inWin(w);
        const mineV = W.map((d) => d.v).filter((x) => typeof x === "number");
        if (!mineV.length) return "No days recorded here yet.";
        const wasV = theirs ? W.map((d) => d.was).filter((x) => typeof x === "number") : [];
        return `${f1(avg(mineV))} ${unit} a day over ${mineV.length} ${mineV.length === 1 ? "day" : "days"}${wasV.length ? ` · was ${f1(avg(wasV))}` : ""}`;
      },
      latest: "",
      readout: (t, w) => {
        const d = pick(t, w);
        const showWas = !!theirs && !w.hidden.has("was");
        return { t: d.t, time: `${dayLabel(new Date(d.t * 1000))}${d.iso === today ? " · today so far" : ""}`,
          vals: w.hidden.has("v") ? [] : [{ k: title, v: fmt(d.v), was: showWas ? (typeof d.was === "number" ? f1(d.was) : "—") : null, swc: "sw box", sw: "background:var(--c-return)" }],
          tail: showWas && d.wasIso ? `was = ${dayLabelY(dOf(d.wasIso))}` : "" };
      },
      snaps: (w) => inWin(w).map((d) => d.t),
      snapLabel: (t) => dayLabel(new Date(t * 1000)),
      panels: (w) => {
        const W = inWin(w);
        const showV = !w.hidden.has("v"), showB = !!theirs && !w.hidden.has("was");
        const vals = W.flatMap((d) => [showV ? d.v : null, showB ? d.was : null]).filter((x) => typeof x === "number");
        const top = Math.max(5, Math.ceil(Math.max(0, ...vals) / 5) * 5);
        const H = 150, y = (x) => H - (Math.max(0, x) / top) * H;
        const ticks = [top, top / 2, 0].map((v) => ({ v, y: y(v), top: `${((y(v) / H) * 100).toFixed(2)}%` }));
        const slot = (86400 / w.span) * 1000;
        const both = showV && showB;
        const bw = both ? slot * 0.34 : slot * 0.6, gap = slot * 0.04;
        const bar = (x, v, fill) => (typeof v === "number" && v > 0 ? `<rect x="${x.toFixed(1)}" y="${y(v).toFixed(1)}" width="${bw.toFixed(1)}" height="${(H - y(v)).toFixed(1)}" fill="${fill}"></rect>` : "");
        const bars = W.map((d) => {
          const cx = w.x(d.t);
          return (showV ? bar(both ? cx - bw - gap / 2 : cx - bw / 2, d.v, d.t === w.at ? "var(--accent)" : "var(--c-return)") : "")
            + (showB ? bar(both ? cx + gap / 2 : cx - bw / 2, d.was, "var(--c-base)") : "");
        }).join("");
        return `<div class="ck-p" style="height:${H}px">${ChartKit.ylabs(ticks, (v) => (v ? String(v) : "0"))}
          <svg viewBox="0 0 1000 ${H}" preserveAspectRatio="none" aria-hidden="true">${ChartKit.grid(ticks)}${bars}</svg>${vals.length ? "" : `<div class="ck-empty">${esc(showV || showB ? empty : "Both are hidden. Turn one on below.")}</div>`}</div>`;
      },
      legend: [{ id: "v", label: `${title} · ${unit}`, swc: "sw box", sw: "background:var(--c-return)" }, ...(theirs ? [{ id: "was", label: label.split(" · ")[0], swc: "sw box", sw: "background:var(--c-base)" }] : [])],
    });
  }

  _historyTab() {
    const sel = this._sel("hx");
    const toolbar = this._hxToolbar();
    const msgs = this._hxMsgs();
    const roll = this._rolls(sel);
    const ha = this._need("hist", msgs.hist, roll);
    const ca = this._need("chart", msgs.chart, roll);
    if (!ha) return `<main>${toolbar}<div class="empty">Loading history…</div></main>`;
    if (ha.error) return `<main>${toolbar}<div class="band"><div class="empty">${esc(ha.error)}</div></div></main>`;
    const h = ha.data;
    // The first day kept: the calendar and ‹ stop there.
    if (h.first_day && h.first_day !== this._hxFirst) { this._hxFirst = h.first_day; requestAnimationFrame(() => this._render()); }
    const cfg = this._settings;
    const on = sel.cmp.kind !== "none";
    const k = h.kpis, b = on ? h.base_kpis : null;
    const label = on && h.base_range ? sel.cmp.label : "";
    const period = sel.rolling ? "last 24 h" : sel.label;
    const est = (what) => (label ? `<span class="est">${what}: ${esc(label)}</span>` : "");
    const sections = [];
    if (cfg) sections.push(`<section><div class="sl">When each loop was open · ${esc(period)}${est("thin strip")}</div><div class="band">${this._tlChart(h, label)}</div></section>`);
    const chart = !ca ? `<div class="empty">Loading the chart…</div>` : ca.error ? `<div class="empty">The chart could not be loaded: ${esc(ca.error)}</div>` : this._maniChart(ca.data, label);
    sections.push(`<section><div class="sl">Manifold temperatures · ${esc(period)}${est("faint lines")}</div><div class="band">${chart}</div></section>`);

    const was = (w, unit) => (w == null ? "" : ` · was ${f1(w)}${unit}`);
    const heat = `<section><div class="sl">Heat into the floor <span class="est">≈ estimate · kWh per day${k.kwh_per_day != null ? " · " + f1(k.kwh_per_day) + " a day" + was(b?.kwh_per_day, "") : ""}</span></div><div class="band">${
      this._data?.calibrated === false ? `<div class="empty">Calibrate flow to estimate the heat. Rotameter readings give each loop's flow.</div>`
        : this._dayChart("heat", h, label, { value: (d) => d.kwh, unit: "kWh", title: "Heat", empty: "No heat recorded on these days yet." })}</div></section>`;
    const pumpHours = this._data?.pump?.plug
      ? `<section><div class="sl">Manifold pump · hours per day <span class="est">${f1(k.pump_hours)} h a day${was(b?.pump_hours, " h")}</span></div><div class="band">${
        this._dayChart("pumph", h, label, { value: (d) => d.pump_min / 60, unit: "h", title: "Pump ran", empty: "The pump has not run on these days." })}<div class="small note">Runs only while a loop is open.</div></div></section>` : "";
    sections.push(pumpHours ? `<div class="split">${heat}${pumpHours}</div>` : heat);

    if (cfg) {
      const loops = Object.values(cfg.loops).sort((a, b2) => a.n - b2.n);
      const perDay = h.days.length <= 14;
      const head = `<tr><th>Loop</th>${perDay ? h.days.map((d) => `<th>${dOf(d.date).toLocaleDateString([], { weekday: "short" })}</th>`).join("") : ""}<th>Total</th><th>${perDay ? "" : "A day"}</th></tr>`;
      const rows = loops.map((l) => {
        const hrs = h.days.map((d) => (d.open_min[String(l.n)] || 0) / 60);
        const total = hrs.reduce((a, x) => a + x, 0);
        return `<tr><td>${esc(fullName(l))}</td>${perDay ? hrs.map((x) => `<td>${x.toFixed(1)}</td>`).join("") : ""}<td><b>${total.toFixed(0)} h</b></td><td>${perDay ? "" : (total / (h.days.length || 1)).toFixed(1) + " h"}</td></tr>`;
      }).join("");
      sections.push(`<section><div class="sl">Open hours per loop · ${esc(period)}</div><div class="band scroll"><table class="tbl">${head}${rows}</table></div></section>`);
    }

    const log = [...h.log].reverse();
    const oneDay = h.range[0] === h.range[1];
    const logRows = log.length ? log.slice(0, this._s.allLog ? log.length : 8).map((e) =>
      `<div class="row log"><span class="time">${oneDay ? hhmm(e.t) : new Date(e.t * 1000).toLocaleDateString([], { weekday: "short", day: "numeric" }) + " " + hhmm(e.t)}</span><div class="grow"><div>${esc(e.what)}</div><div class="sub">${esc(e.why)}</div></div></div>`).join("")
      : `<div class="row"><div class="grow small">Nothing moved in this range.</div></div>`;
    const more = log.length > 8 ? `<div class="row"><div class="grow small">${this._s.allLog ? log.length : 8} of ${log.length} entries</div><button class="btn sm quiet" data-act="all-log">${this._s.allLog ? "Show fewer" : "Show all"}</button></div>` : "";
    sections.push(`<section><div class="sl">Why loops moved · ${esc(period)} <span class="est">— also in the Home Assistant logbook</span></div><div class="band">${logRows}${more}</div></section>`);
    return `<main>${toolbar}${sections.join("")}</main>`;
  }




}

customElements.get("ha-panel-underfloor-heating-page") || customElements.define("ha-panel-underfloor-heating-page", UnderfloorHeatingPage);
// The preview tool mounts the page under its own short tag.
customElements.get("underfloor-heating-page") || customElements.define("underfloor-heating-page", class extends UnderfloorHeatingPage {});
