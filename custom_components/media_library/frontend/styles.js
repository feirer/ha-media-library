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
.app{container-type:inline-size;max-width:1720px;margin:0 auto;min-height:100vh;min-height:calc(100dvh - var(--safe-area-inset-top,0px) - var(--safe-area-inset-bottom,0px));display:flex;flex-direction:column;padding:0 clamp(16px,2.5vw,32px) 24px;--n:3;--gap:12px}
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
.options label,.list label{display:flex;align-items:center;gap:12px;min-height:44px;padding:0 8px;cursor:pointer}
input[type=checkbox]{width:20px;height:20px;margin:0;accent-color:var(--accent);flex:none}
.card{border-radius:var(--round);background:var(--card);box-shadow:inset 0 0 0 1px var(--line);padding:8px 12px}
.list label+label{border-top:1px solid var(--line)}.list .sub{margin-left:auto;text-align:right}
.line{display:flex;align-items:center;flex-wrap:wrap;gap:4px 16px;min-height:52px;padding:4px 8px}.line+.line,.grid+.line{border-top:1px solid var(--line)}.line>.sub{margin-left:auto}.line+.sub{padding:8px 8px 12px}.card>.grid{padding:0 8px 16px}
.bar{display:block;height:4px;overflow:hidden;background:rgb(255 255 255/.32)}.bar>span{display:block;height:100%;background:#fff}.art .bar{position:absolute;inset:auto 0 0}
.scenes .art{aspect-ratio:16/9}.scenes .row{grid-auto-columns:calc((100% - (var(--n) - 1)*var(--gap))/var(--n)*2 + var(--gap))}.caption{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:0 12px}
.progress{display:grid;gap:8px;max-width:420px}.progress .bar,.line .bar{border-radius:2px}.line .bar{width:120px;margin-top:4px;background:var(--line)}.line .bar>span{background:var(--text)}.stage:not(.picture) .bar{background:var(--line)}.stage:not(.picture) .bar>span{background:var(--text)}
.thumb{min-width:52px;padding:0 14px;gap:2px}
section>.note{margin-bottom:12px}section>.grid+.actions{margin-top:20px}.hideable{position:relative;min-width:0}.hideable>.round{position:absolute;top:4px;left:4px;background:rgb(10 10 12/.78);color:#fff}.tick{position:absolute;top:8px;left:8px;display:flex;padding:4px;border-radius:50%;background:rgb(10 10 12/.78);color:#fff}.pick[aria-pressed=false]>:not(.tick){opacity:.4}.pick{position:relative;padding:0;border:0;background:none;text-align:left;cursor:pointer}
.about{display:grid;grid-template-columns:minmax(0,68ch) minmax(180px,1fr);gap:20px 56px;align-items:start}
.prose{font-size:17px;line-height:1.65;white-space:pre-line;overflow-wrap:break-word}.prose.clamp{display:-webkit-box;-webkit-line-clamp:5;-webkit-box-orient:vertical;overflow:hidden}
dl,dd{margin:0}dl{display:grid;gap:14px}dt{color:var(--soft);font-size:13px}dd{line-height:1.4;overflow-wrap:anywhere}
.link{display:inline-flex;align-items:center;gap:4px;min-height:44px;padding:0;border:0;background:none;color:var(--text);font-weight:600;cursor:pointer}
.onstage.top{align-items:flex-start}section>.filters{margin-bottom:20px}
.rowhead{display:flex;align-items:center;gap:4px;min-height:44px;margin-bottom:8px}.rowhead h2{flex:1;min-width:0}
.arrow{display:none}@media(hover:hover) and (pointer:fine){.arrow{display:inline-flex}}
.row{display:grid;grid-auto-flow:column;grid-auto-columns:calc((100% - (var(--n) - 1)*var(--gap))/var(--n) - var(--peek,0px));gap:var(--gap);overflow-x:auto;scroll-snap-type:x proximity;scrollbar-width:none;padding:4px;margin:-4px}
.row>*{scroll-snap-align:start;scroll-margin-left:4px}
.grid{display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr));gap:20px var(--gap)}
.poster{display:flex;flex-direction:column;min-width:0;border-radius:var(--small)}
.art{position:relative;display:block;aspect-ratio:2/3;margin-bottom:8px;border-radius:var(--small);overflow:hidden;background:var(--card);box-shadow:inset 0 0 0 1px var(--line)}
.art img{display:block;width:100%;height:100%;object-fit:cover}.noart{display:flex;align-items:center;justify-content:center;width:100%;height:100%;color:var(--soft);--mdc-icon-size:32px}
@media(hover:hover){.person:hover .name{text-decoration:underline}.art img{transition:transform .2s}.poster:hover img{transform:scale(1.03)}}@media(prefers-reduced-motion:reduce){.art img{transition:none}}
.badge{position:absolute;top:8px;right:8px;display:flex;padding:5px;border-radius:50%;background:rgb(10 10 12/.78);color:#fff;--mdc-icon-size:16px}.badge ha-icon{--mdc-icon-size:16px}
.name{font-weight:500;line-height:1.3;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;overflow-wrap:anywhere}
.sub{color:var(--soft);font-size:13px;line-height:1.4}.poster .sub{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.poster .note{white-space:normal;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical}
  .tip{display:flex;align-items:center;flex-wrap:wrap;gap:12px;padding:12px 16px}.tip p{flex:1 1 260px;margin:0;line-height:1.5;overflow-wrap:anywhere}
.current .art{outline:3px solid var(--accent);outline-offset:-3px}
.person{border-radius:var(--small);display:flex;flex-direction:column;align-items:center;text-align:center;min-width:0}.person img,.person .noart{width:min(100%,104px);height:auto;aspect-ratio:1;object-fit:cover;border-radius:50%;margin-bottom:8px;background:var(--card)}
.filters,.chips{display:flex;flex-wrap:wrap;gap:8px}.filters{gap:8px 16px}
.chip{min-height:44px;padding:0 16px;border:0;border-radius:22px;background-color:var(--card);box-shadow:inset 0 0 0 1px var(--line);cursor:pointer;max-width:100%}
.chip[aria-pressed=true]{background:var(--accent);color:var(--on-accent);box-shadow:none}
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
@container(min-width:600px){.app>*{--n:4;--gap:16px}}
@container(min-width:850px){.app>*{--n:6}}
@container(min-width:1300px){.app>*{--n:8}}
@container(max-width:849px){.wide{display:none}.slim{display:inline-flex}.about{grid-template-columns:minmax(0,1fr)}dl{grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}}
@container(max-width:599px){.actions>.facts{flex-basis:100%}.onstage{gap:16px;flex-direction:column;align-items:flex-start}header nav a{padding:0 8px}.list label{flex-wrap:wrap;padding:8px}.list .sub{margin-left:32px;width:100%;text-align:left}}
/* TV mode: room for overscan, one clear frame, nothing that needs a pointer. */
.app.tv{padding:16px 48px 27px;font-size:16px}.app.tv>*{--n:6;--gap:16px}
.tv header{position:static}.tv header nav a{font-size:18px;padding:0 16px}
.tv :is(select,.segments,.menu,.arrow,.slim){display:none}.tv .wide{display:block}
.tv .prose.clamp{-webkit-line-clamp:3}.tv footer a{pointer-events:none}
.tv .row{padding:8px;margin:-8px}.tv .stage.picture{min-height:min(340px,62vh)}
.tv :focus{outline:4px solid var(--text);outline-offset:3px}.tv .picture :focus{outline-color:#fff}
.tv :is(.searchbox,.list) :focus{outline:none}.tv .list label:focus-within{outline:4px solid var(--text);outline-offset:-2px;border-radius:var(--small)}.tv .searchbox:focus-within{box-shadow:inset 0 0 0 4px var(--text)}
`;
