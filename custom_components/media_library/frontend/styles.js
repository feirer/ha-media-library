import { css } from './lit.js';

// Fluvy's variables first, Home Assistant's own as the fallback for every other theme.
export const styles = css`
:host{--page:var(--fluvy-page,var(--primary-background-color));--card:var(--fluvy-card,var(--card-background-color));--inset:var(--fluvy-inset,var(--secondary-background-color));
  --text:var(--fluvy-text,var(--primary-text-color));--soft:var(--fluvy-text-secondary,var(--secondary-text-color));--line:var(--fluvy-border,var(--divider-color));
  --accent:var(--fluvy-accent,var(--primary-color));--on-accent:var(--fluvy-text-on-accent,var(--text-primary-color));--round:var(--fluvy-radius-card,20px);--small:var(--fluvy-radius-control,12px);
  display:block;min-height:100%;background:var(--page);color:var(--text);font-family:var(--fluvy-font-sans,var(--ha-font-family-body,inherit));font-size:15px;line-height:1.5}
*{box-sizing:border-box}
h1,h2,p{margin:0}h1{font-size:clamp(26px,3.4cqw,42px);line-height:1.15;font-weight:600;text-wrap:balance}h2{font-size:18px;font-weight:600}
a{color:inherit;text-decoration:none}button,input,select{font:inherit;color:inherit}ha-icon{--mdc-icon-size:20px;display:inline-flex;flex:none}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}main:focus{outline:none}
.hidden{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.app{container-type:inline-size;position:relative;max-width:1720px;margin:0 auto;min-height:100vh;min-height:calc(100dvh - var(--safe-area-inset-top,0px) - var(--safe-area-inset-bottom,0px));display:flex;flex-direction:column;padding:0 clamp(16px,2.5vw,32px) 24px;--n:3;--w:2;--gap:12px}
header{position:sticky;top:var(--safe-area-inset-top,0px);z-index:3;display:flex;align-items:center;gap:8px;min-height:64px;background:var(--page)}
header nav{display:flex;gap:4px;flex:1;min-width:0;overflow-x:auto;scrollbar-width:none}
header nav a{display:flex;align-items:center;min-height:44px;padding:0 12px;color:var(--soft);font-weight:500;white-space:nowrap;border-bottom:2px solid transparent}
header nav a[aria-current]{color:var(--text);border-color:var(--accent)}header :focus-visible{outline-offset:-3px}
.round{display:inline-flex;align-items:center;justify-content:center;width:44px;height:44px;flex:none;border:0;border-radius:50%;background:none;cursor:pointer}
.round[aria-current]{background:var(--card)}
main{display:flex;flex-direction:column;gap:28px;padding-top:8px}
section{min-width:0}section>h2{margin-bottom:12px}
.stage{position:relative;display:flex;align-items:flex-end;border-radius:var(--round);background:var(--card);box-shadow:inset 0 0 0 1px var(--line)}
.stage.picture{min-height:clamp(340px,56vh,580px);background:#15161a;color:#fff;--soft:#d4d5da}
.backdrop{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 20%;border-radius:inherit}
.picture::after{content:"";position:absolute;inset:0;border-radius:inherit;background:linear-gradient(to top,rgb(10 10 12/.94),rgb(10 10 12/.62) 45%,rgb(10 10 12/.12))}
.onstage{position:relative;z-index:1;display:flex;align-items:flex-end;gap:24px;width:100%;padding:clamp(18px,3cqw,36px)}
.words{display:flex;flex-direction:column;gap:10px;min-width:0;flex:1}.eyebrow,.facts,.hint{color:var(--soft)}
.cover{width:clamp(96px,15cqw,200px);aspect-ratio:2/3;object-fit:cover;border-radius:var(--small);flex:none}
.actions{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-top:4px}
.button{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:44px;padding:0 18px;border:0;border-radius:22px;background-color:var(--card);box-shadow:inset 0 0 0 1px var(--line);font-weight:500;cursor:pointer;max-width:100%}
.stage:not(.picture) .button{background-color:var(--inset)}
.picture .button{background-color:rgb(255 255 255/.17);box-shadow:none}.picture .button[aria-pressed=true]{background-color:#fff;color:#15161a}
.button[aria-pressed=true]{background-color:var(--text);color:var(--page)}
.stage .button.main,.button.main{background-color:var(--accent);color:var(--on-accent);box-shadow:none}.picture .button.main{box-shadow:inset 0 0 0 1px rgb(255 255 255/.4)}
.button[disabled]{cursor:default;color:var(--soft)}
select.button,select.chip{appearance:none;padding-right:36px;background-image:linear-gradient(45deg,transparent 50%,currentColor 50%),linear-gradient(-45deg,transparent 50%,currentColor 50%);background-size:5px 5px;background-repeat:no-repeat;background-position:right 19px center,right 14px center}
option{background:var(--card);color:var(--text)}
.menu{position:relative}.menu summary{list-style:none}.menu summary::-webkit-details-marker{display:none}
.options{position:absolute;bottom:calc(100% + 8px);left:0;z-index:4;min-width:220px;padding:8px;border-radius:var(--small);background:var(--card);color:var(--text);box-shadow:0 0 0 1px var(--line),0 8px 28px rgb(0 0 0/.35)}
.options label{display:flex;align-items:center;gap:12px;min-height:44px;padding:0 8px;cursor:pointer}
input[type=checkbox]{width:20px;height:20px;margin:0;accent-color:var(--accent);flex:none}
.card{border-radius:var(--round);background:var(--card);box-shadow:inset 0 0 0 1px var(--line);padding:8px 12px}
.season{display:flex;align-items:center;gap:4px}.season+.season{border-top:1px solid var(--line)}.season{padding:8px}.season>p{flex:1;min-width:0}.where{display:block}.season .options{left:auto;right:0}
.line{display:flex;align-items:center;flex-wrap:wrap;gap:4px 16px;min-height:52px;padding:4px 8px}.line+.line,.grid+.line{border-top:1px solid var(--line)}.line>.sub{margin-left:auto}.line+.sub{padding:8px 8px 12px}.card>.grid{padding:0 8px 16px}
.bar{display:block;height:4px;overflow:hidden;background:rgb(255 255 255/.32)}.bar>span{display:block;height:100%;background:var(--accent)}.art .bar{position:absolute;inset:auto 0 0}
.scenes .row{grid-auto-columns:calc((100% - (var(--n) - 1)*var(--gap))/var(--n)*2 + var(--gap))}
.progress{display:grid;gap:8px;max-width:420px}.progress .bar,.line .bar{border-radius:2px}.line .bar{width:120px;margin:4px 0 0 auto;background:var(--line)}.line .bar>span{background:var(--text)}.stage:not(.picture) .bar{background:var(--line)}.stage:not(.picture) .bar>span{background:var(--text)}
.facts input[type=date]{margin-left:8px;color:var(--text);font-weight:500}.picture .facts input[type=date]{color:#fff;color-scheme:dark}
.thumb{min-width:52px;padding:0 14px;gap:2px}
section>.note{margin-bottom:12px}.list+.note{margin-top:12px}section>.grid+.actions{margin-top:20px}.tick{position:absolute;top:8px;left:8px;display:flex;padding:4px;border-radius:50%;background:rgb(10 10 12/.78);color:#fff}.pick[aria-pressed=false]>:not(.tick){opacity:.4}.pick{position:relative;padding:0;border:0;background:none;text-align:left;cursor:pointer}
.about{display:grid;grid-template-columns:minmax(0,68ch) minmax(180px,1fr);gap:20px 56px;align-items:start}
.prose{font-size:17px;line-height:1.65;white-space:pre-line;overflow-wrap:break-word}.prose.clamp{display:-webkit-box;-webkit-line-clamp:5;-webkit-box-orient:vertical;overflow:hidden}
dl,dd{margin:0}dl{display:grid;gap:14px}dt{color:var(--soft);font-size:13px}dd{line-height:1.4;overflow-wrap:anywhere}
.link{display:inline-flex;align-items:center;gap:4px;min-height:44px;padding:0;border:0;background:none;color:var(--text);font-weight:600;cursor:pointer}
.onstage.top{align-items:flex-start}section>.filters{margin-bottom:20px}
.rowhead{position:relative;z-index:1;display:flex;align-items:center;gap:4px;min-height:44px;margin-bottom:8px}.rowhead h2{flex:1;min-width:0}
.arrow{display:none}@media(hover:hover) and (pointer:fine){.arrow{display:inline-flex}}
.row{display:grid;grid-auto-flow:column;grid-auto-columns:calc((100% - (var(--n) - 1)*var(--gap))/var(--n) - var(--peek,0px));gap:var(--gap);overflow-x:auto;scroll-snap-type:x proximity;scrollbar-width:none;padding:28px 4px;margin:-28px -4px}
.row>*{scroll-snap-align:start;scroll-margin-left:4px}
.grid{display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr));gap:20px var(--gap)}
.poster{display:flex;flex-direction:column;min-width:0;border-radius:var(--small)}
.art{position:relative;display:block;aspect-ratio:2/3;margin-bottom:8px;border-radius:var(--small);overflow:hidden;background:var(--card);box-shadow:inset 0 0 0 1px var(--line)}
.art img{display:block;width:100%;height:100%;object-fit:cover}.noart{display:flex;align-items:center;justify-content:center;width:100%;height:100%;color:var(--soft);--mdc-icon-size:32px}
@media(hover:hover){.person:hover .name{text-decoration:underline}}
.badge{position:absolute;top:8px;right:8px;display:flex;padding:5px;border-radius:50%;background:rgb(10 10 12/.78);color:#fff;--mdc-icon-size:16px}.badge ha-icon{--mdc-icon-size:16px}
.item{position:relative;min-width:0;align-self:start}.text{display:flex;flex-direction:column;gap:2px;min-width:0}
.answer{display:flex;align-items:center;flex-wrap:wrap;gap:0 7px;min-height:24px;color:var(--soft);font-size:13px;line-height:24px}.answer ha-icon{--mdc-icon-size:16px}.answer .logo{--mdc-icon-size:20px}.word{min-width:0;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}.thumbs{display:flex;gap:1px}
.done>:is(img,.noart){opacity:.36}.done{background:#0c0c0e}.done>.tick{inset:0;padding:0;align-items:center;justify-content:center;border-radius:0;background:none;--mdc-icon-size:36px}.done>.tick ha-icon{--mdc-icon-size:36px}
.steps{display:flex;gap:2px}.bar.steps>span{flex:1;background:rgb(255 255 255/.32)}.bar.steps>.on{background:var(--accent)}
.dots{position:absolute;right:-10px;bottom:-10px;background:none;z-index:1}.dots:not(:focus-visible){opacity:0;pointer-events:none}.strip>.dots{position:relative;right:0;bottom:0;opacity:1;pointer-events:auto}
@media(hover:none){.dots:not(:focus-visible){opacity:1;pointer-events:auto}.item:not(.strip) :is(.answer,.note){padding-right:26px}}
.glow{position:absolute;object-fit:cover;pointer-events:none}.peek>.glow{inset:0;width:100%;height:100%;filter:blur(34px);opacity:.7}
.poster{position:relative}
@media(hover:hover){.item:not(.strip):hover .art{transform:scale(1.03)}}
.art{transition:transform .14s ease-out}@keyframes show{from{opacity:0}}@keyframes grow{from{opacity:0;transform:scale(.75)}}
.item.wide .art{aspect-ratio:16/9}.grid.wide{display:grid;grid-template-columns:repeat(var(--w),minmax(0,1fr))}.item.wide .name{-webkit-line-clamp:1}
.grid.strip{grid-template-columns:repeat(auto-fill,minmax(min(100%,440px),1fr));gap:8px 20px}
.item.strip{display:flex;align-items:center;gap:8px;min-height:132px;padding:10px;border-radius:16px;overflow:hidden}.strip>.poster{flex:1;flex-direction:row;align-items:center;gap:14px}.strip .art{width:75px;flex:none;margin:0;border-radius:8px}.strip .name{font-size:16px}.strip .sub{white-space:normal}
.strip>.glow{display:none;left:-30px;top:-30px;width:220px;aspect-ratio:2/3;filter:blur(26px);opacity:.35}.strip>.tools{display:none;position:relative;flex-wrap:nowrap}
@media(hover:hover){.item.strip:is(:hover,:focus-within){background:var(--card)}.strip:hover>.glow{display:block;animation:show .3s}.strip:is(:hover,:focus-within)>.tools{display:flex;animation:show .2s}.strip:is(:hover,:focus-within)>.tools .main{display:none}}
.tools{display:flex;flex-wrap:wrap;gap:8px}.tools .main{flex:1 1 auto}.tool{box-shadow:inset 0 0 0 1.5px var(--line);background:var(--inset);transition:background .16s}.tool[aria-pressed=true]{background:var(--accent);color:var(--on-accent);box-shadow:none}
.peek{position:absolute;z-index:4;visibility:hidden;width:min(360px,calc(100% - 24px));animation:grow .24s cubic-bezier(.2,.9,.3,1.15)}.open{position:relative;border-radius:18px;background:var(--card);box-shadow:0 0 0 1px var(--line),0 24px 60px rgb(0 0 0/.55)}
.scene{position:relative;display:block;aspect-ratio:16/9;overflow:hidden;border-radius:18px 18px 0 0;background:#15161a;color:#fff}.scene>img{display:block;width:100%;height:100%;object-fit:cover}.scene::after{content:"";position:absolute;inset:0;background:linear-gradient(to top,rgb(12 12 14/.92),transparent 62%)}
.scene>.title{position:absolute;z-index:1;left:16px;right:16px;bottom:14px;font-size:21px;line-height:1.2;font-weight:700;overflow-wrap:anywhere}.scene>.bar{position:absolute;z-index:1;inset:auto 0 0;height:5px}
.inside{display:grid;gap:10px;padding:14px 16px 16px}.services{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:14px}.service{display:flex;align-items:center;gap:6px}.fact{display:flex;gap:9px;font-size:14px;line-height:20px;overflow-wrap:anywhere}.fact ha-icon{--mdc-icon-size:18px}
:is(.peek,#more) .thumb{min-width:44px;padding:0 9px}:is(.peek,#more) .thumb[aria-pressed=false]{background-color:var(--inset)}:is(.peek,#more) .thumb[aria-pressed=true]{background-color:var(--accent);color:var(--on-accent);box-shadow:none}:is(.peek,#more) .actions{justify-content:space-between;gap:6px}
#more>.card-open{display:block;padding:0 0 env(safe-area-inset-bottom)}#more form{padding:0 16px 16px}@media(min-width:700px){#more{width:380px;margin:auto;border-radius:18px}}
.views{display:flex;margin-left:auto;padding:4px;border-radius:26px;background:var(--card);box-shadow:inset 0 0 0 1px var(--line)}.views button{display:flex;align-items:center;justify-content:center;width:44px;height:36px;padding:0;border:0;border-radius:18px;background:none;cursor:pointer}.views [aria-pressed=true]{background:var(--accent);color:var(--on-accent)}
.top{display:flex;align-items:flex-start;gap:16px}.top>.wide{flex:1;min-width:0}
@media(prefers-reduced-motion:reduce){.item .art{transition:none;transform:none!important}.peek,.item .glow,.item .tools{animation:none!important}}
[aria-busy=true]{opacity:.6}.name{font-weight:500;line-height:1.3;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;overflow-wrap:anywhere}
.sub{color:var(--soft);font-size:13px;line-height:1.4}.poster .sub{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.poster .note{white-space:normal;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical}
  .tip{display:flex;align-items:center;flex-wrap:wrap;gap:12px;padding:12px 16px}.tip p{flex:1 1 260px;margin:0;line-height:1.5;overflow-wrap:anywhere}
.current .art{outline:3px solid var(--accent);outline-offset:-3px}
.person{border-radius:var(--small);display:flex;flex-direction:column;align-items:center;text-align:center;min-width:0}.person img,.person .noart{width:min(100%,104px);height:auto;aspect-ratio:1;object-fit:cover;border-radius:50%;margin-bottom:8px;background:var(--card)}
.filters,.chips{display:flex;flex-wrap:wrap;gap:8px}.filters{gap:8px 16px}
.chip{min-height:44px;padding:0 16px;border:0;border-radius:22px;background-color:var(--card);box-shadow:inset 0 0 0 1px var(--line);cursor:pointer;max-width:100%}
.chip[aria-pressed=true]{background:var(--accent);color:var(--on-accent);box-shadow:none}
.chip:has(ha-icon){display:inline-flex;align-items:center;gap:8px}
.segments{display:flex;gap:4px;padding:4px;border-radius:26px;background:var(--card);box-shadow:inset 0 0 0 1px var(--line);align-self:flex-start;max-width:100%;overflow-x:auto;scrollbar-width:none}
.segments a{display:flex;align-items:center;gap:8px;min-height:44px;padding:0 18px;border-radius:22px;font-weight:500;white-space:nowrap}.segments span{color:var(--soft)}
.segments a[aria-current]{background:var(--accent);color:var(--on-accent)}.segments a[aria-current] span{color:inherit}.segments :focus-visible{outline-offset:-3px;outline-color:var(--text)}
.searchbox{display:flex;align-items:center;gap:12px;padding:0 18px;border-radius:28px;background:var(--card);box-shadow:inset 0 0 0 1px var(--line)}.searchbox:focus-within{box-shadow:inset 0 0 0 2px var(--accent)}
.searchbox input{flex:1;min-width:0;height:56px;border:0;background:none;font-size:18px;outline:none}
.message{display:flex;flex-direction:column;align-items:center;gap:16px;padding:32px 16px;text-align:center;color:var(--soft)}
footer{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px;margin-top:auto;padding-top:40px;color:var(--soft);font-size:12px}footer>a{display:flex;align-items:center;min-height:44px}footer img{display:block;height:12px}footer p{flex:1 1 280px}footer p a{text-decoration:underline}
.slim{display:none;align-self:flex-start}
dialog{border:0;padding:0;color:var(--text);background:var(--card)}dialog::backdrop{background:rgb(0 0 0/.6)}
.sheet{width:100%;max-width:none;margin:auto 0 0;border-radius:24px 24px 0 0}.sheet>div{display:grid;gap:20px;padding:24px 20px calc(20px + env(safe-area-inset-bottom))}.sheet .filters{gap:12px}.sheet .chip{background-color:var(--inset)}.sheet .chip[aria-pressed=true]{background:var(--accent)}.sheet form{display:grid}
#trailer{width:min(94vw,1200px);max-width:none;border-radius:var(--round);overflow:hidden;background:#000;color:#fff}#trailer form{display:flex;justify-content:flex-end}#trailer iframe{display:block;width:100%;aspect-ratio:16/9;border:0}
@container(min-width:600px){.app>*{--n:4;--w:3;--gap:16px}}
@container(min-width:850px){.app>*{--n:6;--w:4}}
@container(min-width:1300px){.app>*{--n:8;--w:6}}
@container(max-width:849px){.top>.wide{display:none}.slim{display:inline-flex}.about{grid-template-columns:minmax(0,1fr)}dl{grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}}
@container(max-width:599px){.actions>.facts{flex-basis:100%}.onstage{gap:16px;flex-direction:column;align-items:flex-start}header nav a{padding:0 8px}.season .button{padding:0 12px}.season .button span{display:none}}
/* TV mode: room for overscan, one clear frame, nothing that needs a pointer. */
.app.tv{padding:16px 48px 27px;font-size:16px}.app.tv>*{--n:6;--gap:16px}
.tv header{position:static}.tv header nav a{font-size:18px;padding:0 16px}
.tv :is(select,.segments,.menu,.arrow,.slim){display:none}.tv .top>.wide{display:block}
.tv .prose.clamp{-webkit-line-clamp:3}.tv footer a{pointer-events:none}
.tv .row{padding:8px;margin:-8px}.peek.screen{display:flex;align-items:flex-end;pointer-events:none;border-radius:var(--small);background:#15161a;color:#fff;--soft:#d4d5da;box-shadow:0 0 0 4px var(--text),0 24px 60px rgb(0 0 0/.6)}.screen>.scene{position:absolute;inset:0;aspect-ratio:auto;border-radius:inherit}.screen>.scene::after{background:linear-gradient(to right,rgb(12 12 14/.94),rgb(12 12 14/.55) 60%,transparent)}.screen .title{bottom:auto;top:18px;right:35%;font-size:26px}.screen>.inside{position:relative;gap:6px;width:70%;padding:0 16px 18px}.tv .stage.picture{min-height:min(340px,62vh)}
.tv :focus{outline:4px solid var(--text);outline-offset:3px}.tv .picture :focus{outline-color:#fff}
.tv .item>a:focus{outline:none}.tv .item>a:focus .art{outline:4px solid var(--text)}
.tv .searchbox :focus{outline:none}.tv .searchbox:focus-within{box-shadow:inset 0 0 0 4px var(--text)}
`;
