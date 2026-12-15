// 網頁的「點對點導覽」：第一次進站時，依序把畫面上的元件框起來並說明。
// 看完會在瀏覽器記一個標記，下次就不會自動跳出；左側「教學」按鈕可以再看一次。
export default function (component) {
  const { data } = component;
  const DONE_KEY = "biosafety_rag_tour_done";
  const W = window;
  const public_ = !!(data && data.public);

  const keyStep = public_
    ? "貼上你自己的 API 金鑰。<br>金鑰只用在這次瀏覽，<b>不會存到伺服器</b>，重新整理網頁後要再貼一次。"
    : "貼上 API 金鑰。勾下面的「在這台電腦記住金鑰」，下次打開就會自動填好。";
  const historyStep = public_
    ? "以前問過的對話都在這裡，點一下就能回去看。<br>紀錄<b>只存在你自己的瀏覽器</b>，伺服器不保留。"
    : "以前問過的對話都在這裡，點一下就能回去看；垃圾桶可以刪除。";

  const STEPS = [
    { title: "歡迎使用 🧪", text: "這是高防護實驗室（BSL-3 等）的法規問答。<br>回答只根據六份文件（台灣規範／指引、加拿大 CBS／CBH、美國 NIH DRM），每句都附出處。<br><br>花 30 秒帶你看一遍怎麼用。" },
    { find: () => byLabel("模型供應商"), sidebar: true, title: "① 選模型供應商", text: "選你有金鑰的那一家：Claude、Gemini 或 GPT。" },
    { find: () => byLabel("API 金鑰"), sidebar: true, title: "② 貼上 API 金鑰", text: keyStep },
    { find: () => byLabel("模型", true), sidebar: true, title: "③ 選模型", text: "金鑰正確後，這裡會列出能用的模型，用預設的就可以。", optional: true },
    { find: () => q('[data-testid="stChatInput"]'), title: "④ 開始發問", text: "在這裡輸入問題，例如「CBS 3.2.15 規定什麼？」或「BSL-3 前室的門要互鎖嗎？」。" },
    { find: () => byButton("BSL-3 前室"), title: "或點範例問題", text: "不知道問什麼，可以直接點這些範例。", optional: true },
    { title: "⑤ 怎麼看回答", text: "• 內文的 <b>[1]、[2]</b> 是出處，點下面的引用會打開 <b>PDF 原頁，引文標成黃色</b>。<br>• 回答下方灰字說明這題查了哪裡（原文、資料庫或 Wiki）。<br>• 找不到依據時會回覆 <b>「查無依據」</b>，不會自己編。" },
    { find: () => byButton("新對話"), sidebar: true, title: "⑥ 新對話", text: "想換個主題，按這裡開新的對話。" },
    { find: () => bySummary("對話紀錄"), sidebar: true, title: "⑦ 對話紀錄", text: historyStep },
    { find: () => byText('[data-testid="stRadio"]', "Wiki"), sidebar: true, title: "⑧ Wiki 主題頁", text: "切到這裡，可以看門禁、通風、除汙等主題的跨文件整理。" },
    { find: () => byButton("教學"), sidebar: true, title: "完成 🎉", text: "之後想再看一次導覽，按這個「教學」按鈕。<br><br>⚠️ 本系統是課程專題，回答僅供參考，實際作業請以主管機關公告的最新版本為準。" },
  ];

  // ── 找元件 ───────────────────────────────────
  function q(sel) { return document.querySelector(sel); }
  function container(el) { return el && (el.closest('[data-testid="stElementContainer"]') || el); }
  function byLabel(text, exact) {
    const labels = [...document.querySelectorAll('[data-testid="stWidgetLabel"]')];
    const hit = labels.find((l) => l.textContent.trim() === text) || (!exact && labels.find((l) => l.textContent.includes(text)));
    return container(hit);
  }
  function byButton(text) { return container([...document.querySelectorAll("button")].find((b) => b.textContent.includes(text))); }
  function bySummary(text) { return [...document.querySelectorAll('[data-testid="stExpander"]')].find((e) => e.textContent.includes(text)); }
  function byText(sel, text) { return container([...document.querySelectorAll(sel)].find((e) => e.textContent.includes(text))); }
  function visible(el) { if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; }
  function openSidebar() {
    const b = q('button[aria-label="Expand sidebar"], [data-testid="stExpandSidebarButton"] button, [data-testid="stExpandSidebarButton"]');
    if (b) b.click();
  }

  // ── 畫面 ───────────────────────────────────
  function build() {
    const root = document.createElement("div");
    root.id = "biosafety-tour";
    root.innerHTML = `
      <div class="bt-shade"></div>
      <div class="bt-spot"></div>
      <div class="bt-card" role="dialog" aria-live="polite">
        <div class="bt-step"></div>
        <div class="bt-title"></div>
        <div class="bt-text"></div>
        <div class="bt-btns">
          <button class="bt-skip">略過</button>
          <span style="flex:1"></span>
          <button class="bt-prev">上一步</button>
          <button class="bt-next">下一步</button>
        </div>
      </div>`;
    const css = document.createElement("style");
    css.textContent = `
      #biosafety-tour{position:fixed;inset:0;z-index:1000000;font-family:inherit}
      #biosafety-tour .bt-shade{position:fixed;inset:0;background:rgba(0,0,0,.55)}
      #biosafety-tour .bt-spot{position:fixed;border-radius:10px;box-shadow:0 0 0 9999px rgba(0,0,0,.55);
        outline:3px solid #ff4b4b;outline-offset:2px;transition:all .25s ease;pointer-events:none}
      #biosafety-tour .bt-card{position:fixed;width:min(340px,calc(100vw - 24px));background:#fff;color:#222;
        border-radius:12px;padding:16px 18px;box-shadow:0 8px 30px rgba(0,0,0,.35);transition:all .25s ease;
        font-size:15px;line-height:1.6}
      #biosafety-tour .bt-step{font-size:12px;color:#888;margin-bottom:2px}
      #biosafety-tour .bt-title{font-weight:700;font-size:17px;margin-bottom:6px}
      #biosafety-tour .bt-btns{display:flex;gap:8px;margin-top:14px;align-items:center}
      #biosafety-tour button{border-radius:8px;padding:6px 14px;font-size:14px;cursor:pointer;border:1px solid #ccc;background:#fff;color:#333}
      #biosafety-tour .bt-next{background:#ff4b4b;border-color:#ff4b4b;color:#fff}
      #biosafety-tour .bt-skip{border:none;color:#888;padding-left:0}`;
    root.appendChild(css);
    document.body.appendChild(root);
    return root;
  }

  function place(root, el) {
    const spot = root.querySelector(".bt-spot"), shade = root.querySelector(".bt-shade"), card = root.querySelector(".bt-card");
    const vw = window.innerWidth, vh = window.innerHeight, cw = card.offsetWidth, ch = card.offsetHeight;
    if (!el) {                                     // 沒有目標：卡片置中
      spot.style.display = "none"; shade.style.display = "block";
      card.style.left = (vw - cw) / 2 + "px"; card.style.top = Math.max(12, (vh - ch) / 2) + "px";
      return;
    }
    const r = el.getBoundingClientRect(), pad = 6;
    shade.style.display = "none"; spot.style.display = "block";
    Object.assign(spot.style, { left: r.left - pad + "px", top: r.top - pad + "px", width: r.width + pad * 2 + "px", height: r.height + pad * 2 + "px" });
    // 卡片放在目標右邊、下面或上面，哪裡放得下放哪裡
    let left, top;
    if (r.right + 16 + cw < vw) { left = r.right + 16; top = r.top; }
    else if (r.bottom + 16 + ch < vh) { left = r.left; top = r.bottom + 16; }
    else { left = r.left; top = r.top - ch - 16; }
    card.style.left = Math.min(Math.max(12, left), vw - cw - 12) + "px";
    card.style.top = Math.min(Math.max(12, top), vh - ch - 12) + "px";
  }

  async function waitFor(step) {
    if (!step.find) return null;
    if (step.sidebar) openSidebar();
    for (let i = 0; i < 20; i++) {
      const el = step.find();
      if (visible(el)) return el;
      await new Promise((r) => setTimeout(r, 100));
    }
    return null;
  }

  async function run() {
    if (W.__btActive) return;
    W.__btActive = true;
    const root = build();
    let i = 0, current = null;
    const finish = () => {
      localStorage.setItem(DONE_KEY, "1");
      window.removeEventListener("resize", reflow); window.removeEventListener("scroll", reflow, true);
      root.remove(); W.__btActive = false;
    };
    const reflow = () => place(root, current);
    window.addEventListener("resize", reflow); window.addEventListener("scroll", reflow, true);

    async function show(n, dir) {
      let el = await waitFor(STEPS[n]);
      while (!el && STEPS[n].optional) {           // 這一步的元件沒出現（例如還沒填金鑰就沒有模型選單）就跳過
        n += dir;
        if (n < 0 || n >= STEPS.length) return finish();
        el = await waitFor(STEPS[n]);
      }
      i = n; current = el;
      if (el) el.scrollIntoView({ block: "nearest", behavior: "smooth" });
      root.querySelector(".bt-step").textContent = `${i + 1} / ${STEPS.length}`;
      root.querySelector(".bt-title").textContent = STEPS[i].title;
      root.querySelector(".bt-text").innerHTML = STEPS[i].text;
      root.querySelector(".bt-prev").style.visibility = i === 0 ? "hidden" : "visible";
      root.querySelector(".bt-next").textContent = i === STEPS.length - 1 ? "開始使用" : "下一步";
      place(root, el);
      setTimeout(reflow, 300);                     // 捲動或側邊欄展開後再對準一次
    }
    root.querySelector(".bt-next").onclick = () => (i === STEPS.length - 1 ? finish() : show(i + 1, 1));
    root.querySelector(".bt-prev").onclick = () => show(Math.max(0, i - 1), -1);
    root.querySelector(".bt-skip").onclick = finish;
    show(0, 1);
  }

  // 按「教學」：run 數字變大就重播；第一次進站（瀏覽器沒有完成標記）自動播一次
  const runNo = (data && data.run) || 0;
  if (runNo > (W.__btLastRun || 0)) {
    W.__btLastRun = runNo;
    setTimeout(run, 300);
  } else if (!W.__btChecked) {
    W.__btChecked = true;
    if (!localStorage.getItem(DONE_KEY)) setTimeout(run, 1500);   // 等畫面載入完
  }
}
