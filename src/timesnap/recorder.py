# 수정일시: 2026-12-08 14:03
"""녹화. 화면(gui.py)이 띄운 브라우저에서 사람이 한 동작을 단계(셀레늄 IDE 명령)로 받는다. 엣지·크롬만.

브라우저 쪽: 녹화 스크립트(RECORDER_JS)를 새로 열리는 모든 문서(CDP Page.addScriptToEvaluateOnNewDocument)와 지금 문서에
넣는다. 스크립트는 동작을 맨 위 문서에서 두 곳에 남긴다. 콘솔 기록(드라이버가 모아 두므로 다른 출처로 넘어가거나 창이 바로
닫혀도 남음)과 sessionStorage 큐(콘솔 기록을 못 읽는 브라우저용). 프레임 안 동작은 postMessage로 맨 위까지 올리면서
지나온 프레임의 찾기 표현을 붙인다(selectFrame 단계가 된다). 출처가 다른 프레임은 녹화되지 않을 수 있다.
파이썬 쪽: 0.15초마다 콘솔 기록과 큐(__tsTake)를 읽어 동작 번호로 겹친 것을 빼고 단계로 바꿔 listener(kind, data)에 알린다.
listener는 녹화 스레드에서 불리므로 화면은 큐로 받아 화면 스레드에서 처리한다.

동작 → 단계
| 동작 | 단계 |
|---|---|
| 클릭(버튼·링크 등, 안쪽 글자·아이콘을 눌러도 감싼 버튼으로) | click |
| 더블클릭 | doubleClick(바로 앞 클릭 둘은 지움) |
| 글 입력(칸을 떠날 때, Enter 전, 다른 곳 클릭 전) | type. 코드 편집기(contenteditable)는 보이는 글 전체, 비밀번호 칸은 ${password} |
| 입력 칸에서 Enter, 어디서든 Ctrl·Cmd·Alt+Enter | sendKeys ${KEY_ENTER}, ${KEY_CONTROL}${KEY_ENTER} … |
| 목록 고르기·체크 상자·라디오 | select label=…, check·uncheck, click |
| 프레임 안 동작 | 그 앞에 selectFrame(필요하면 relative=top부터) |
| 새 창 | 연 클릭에 opensWindow·windowHandleName=winN, 그다음 selectWindow handle=${winN} |
| 창 닫기 | close(페이지가 스스로 닫은 것으로 보이면 빼고), selectWindow(돌아간 창) |
| 주소창 입력·브라우저의 뒤로·앞으로·새로고침 | open·goBack·goForward·refresh. 동작 뒤 3초 안의 페이지 이동은 그 동작 때문으로 보고 뺀다 |
| 캡처 고르기(요소·여러 요소·끌어서 영역) | capture 찾기 표현 / 표현 & 표현 / region=x,y,너비,높이 |
| 앞 단계 뒤 1초 넘게 걸린 동작(auto_wait) | 그 앞에 pause, 값 = 걸린 밀리초(0.1초 단위). 입력은 치기 시작한 때까지, 이동 뒤는 페이지가 뜬 뒤부터 |

찾기 표현 순서: id(자동 생성으로 보이는 id는 뒤로) → data-testid·aria-label·name·placeholder·title → 링크·버튼 글 →
css 경로 → xpath 위치. 첫 표현이 대상, 나머지는 targets(실행 때 첫 표현이 없으면 차례로 본다).

listener 알림: add(Command 새 단계), change(이미 알린 Command를 고침), remove(이미 알린 Command를 지움),
pickend(캡처 고르기 끝), closed(브라우저가 닫힘), error(글).
"""
from __future__ import annotations

import json
import threading
import time
from collections import deque
from contextlib import contextmanager

from selenium.common.exceptions import UnexpectedAlertPresentException, WebDriverException

from timesnap.side import Command

INTERVAL = 0.15                 # 큐를 비우는 간격(초)
NAV_AFTER_ACTION_MS = 3000      # 동작 뒤 이 안의 페이지 이동은 녹화하지 않음
SUPPRESS_MS = 1500              # 파이썬이 한 이동·스크립트 설치 뒤 이 안의 페이지 이동은 녹화하지 않음
AUTO_WAIT_MIN_MS = 1000         # 앞 단계에서 이만큼 넘게 걸린 동작 앞에 pause(걸린 시간)를 넣음
LOG_MARK = "__ts:"              # 콘솔 기록에서 녹화 동작을 알아보는 머리
PICK_MODES = ("element", "multi", "region")
ACTIONS = {"click": "click", "dblclick": "doubleClick", "type": "type", "keys": "sendKeys", "select": "select",
           "check": "check", "uncheck": "uncheck"}
CLOSED_WORDS = ("invalid session", "disconnected", "not reachable", "no such window", "target window already closed",
                "connection refused", "session deleted")

RECORDER_JS = r"""function (fromNewDoc) {
  if (window.__ts) return;
  const S = window.__ts = { pick: null, picked: [], hover: null, depth: 0, region: null, recorded: new WeakMap(),
                            started: new WeakMap(), lastKeys: 0 };
  const TOP = window === window.top;
  const KEY = '__ts_queue';
  const HTML_NS = 'http://www.w3.org/1999/xhtml';
  const LOG = (console.info || console.log).bind(console);

  // ---------- 큐 ----------
  function store(ev) {
    try { LOG('__ts:' + JSON.stringify(ev)); } catch (e) {}
    try {
      const q = JSON.parse(sessionStorage.getItem(KEY) || '[]');
      q.push(ev);
      sessionStorage.setItem(KEY, JSON.stringify(q));
    } catch (e) {
      (window.__tsMem = window.__tsMem || []).push(ev);
    }
  }
  window.__tsTake = function () {
    let q = [];
    try { q = JSON.parse(sessionStorage.getItem(KEY) || '[]'); sessionStorage.removeItem(KEY); } catch (e) {}
    const mem = window.__tsMem || [];
    window.__tsMem = [];
    return { events: mem.concat(q) };
  };
  function up(msg) { if (!TOP) { try { window.parent.postMessage(msg, '*'); } catch (e) {} } }
  function down(msg) {
    for (const f of document.querySelectorAll('iframe, frame')) {
      try { f.contentWindow.postMessage(msg, '*'); } catch (e) {}
    }
  }
  function emit(ev) {
    ev.id = Math.random().toString(36).slice(2) + Date.now().toString(36);
    ev.t = Date.now();
    ev.url = location.href;
    ev.frames = [];
    if (TOP) store(ev); else up({ __ts: 'ev', ev: ev });
  }

  // ---------- 찾기 표현 ----------
  const ATTRS = ['data-testid', 'data-test-id', 'data-test', 'data-qa', 'aria-label', 'name', 'placeholder', 'title'];
  const TEXT_TAGS = /^(a|button|summary|label|option)$/;
  const TEXT_ROLES = /^(button|link|tab|menuitem|menuitemcheckbox|menuitemradio|option|treeitem|checkbox|radio|switch)$/;
  function tagOf(el) { return el.tagName.toLowerCase(); }
  function count(sel) { try { return document.querySelectorAll(sel).length; } catch (e) { return 0; } }
  function xcount(xp) {
    try { return document.evaluate('count(' + xp + ')', document, null, XPathResult.NUMBER_TYPE, null).numberValue; }
    catch (e) { return 0; }
  }
  function cssStr(s) { return '"' + s.replace(/\\/g, '\\\\').replace(/"/g, '\\"') + '"'; }
  function xStr(s) {
    if (s.indexOf('"') < 0) return '"' + s + '"';
    if (s.indexOf("'") < 0) return "'" + s + "'";
    return 'concat("' + s.split('"').join('", \'"\', "') + '")';
  }
  function stableId(id) {
    return !!id && !/\d{3,}|[0-9a-f]{8,}|^[:_\d]|^(ember|react|mui|radix|headlessui|rc_|ext-|gwt-|cdk-|mat-|ng-|yui)/i.test(id);
  }
  function uniqueId(el) { return !!el.id && count('#' + CSS.escape(el.id)) === 1; }
  function anchor(n) { return !!n.id && stableId(n.id) && uniqueId(n); }
  function siblings(n) {
    const p = n.parentElement;
    return p ? Array.prototype.filter.call(p.children, function (c) { return c.tagName === n.tagName; }) : [n];
  }
  function cssPath(el) {
    const parts = [];
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      if (n !== el && anchor(n)) { parts.unshift('#' + CSS.escape(n.id)); break; }
      const t = tagOf(n);
      if (t === 'html') { parts.unshift('html'); break; }
      const same = siblings(n);
      parts.unshift(same.length > 1 ? t + ':nth-of-type(' + (same.indexOf(n) + 1) + ')' : t);
    }
    return parts.join(' > ');
  }
  function xpath(el) {
    const parts = [];
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      if (n !== el && anchor(n)) return '//*[@id=' + xStr(n.id) + ']/' + parts.join('/');
      const name = n.namespaceURI === HTML_NS ? tagOf(n) : '*[name()=' + xStr(n.tagName) + ']';
      parts.unshift(name + '[' + (siblings(n).indexOf(n) + 1) + ']');
    }
    return '/' + parts.join('/');
  }
  function textOf(el) { return (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim(); }
  function locate(el) {
    const out = [], seen = {};
    function add(loc, kind) { if (!seen[loc]) { seen[loc] = 1; out.push([loc, kind]); } }
    const t = tagOf(el);
    const idOk = uniqueId(el);
    if (idOk && stableId(el.id)) add('id=' + el.id, 'id');
    for (const a of ATTRS) {
      const v = el.getAttribute(a);
      if (!v || v.length > 80) continue;
      const sel = t + '[' + a + '=' + cssStr(v) + ']';
      if (a === 'name' && document.getElementsByName(v).length === 1) add('name=' + v, 'name');
      else if (count(sel) === 1) add('css=' + sel, 'css:attributes');
    }
    const role = el.getAttribute('role') || '';
    if (TEXT_TAGS.test(t) || TEXT_ROLES.test(role)) {
      const txt = textOf(el);
      if (txt && txt.length <= 60) {
        if (t === 'a' && el.hasAttribute('href')) {
          if (xcount('//a[normalize-space()=' + xStr(txt) + ']') === 1) add('linkText=' + txt, 'linkText');
        } else {
          const xp = role ? '//*[@role=' + xStr(role) + ' and normalize-space()=' + xStr(txt) + ']'
                          : '//' + t + '[normalize-space()=' + xStr(txt) + ']';
          if (xcount(xp) === 1) add('xpath=' + xp, 'xpath:innerText');
        }
      }
    }
    if (idOk && !stableId(el.id)) add('id=' + el.id, 'id');
    add('css=' + cssPath(el), 'css:finder');
    add('xpath=' + xpath(el), 'xpath:position');
    return out;
  }
  function best(el) { return locate(el)[0][0]; }

  // ---------- 입력 칸 ----------
  const TEXT_TYPES = /^(text|search|email|url|tel|password|number|date|datetime-local|month|week|time)?$/;
  function editableOf(el) {
    if (!el || el.nodeType !== 1) return null;
    const t = tagOf(el);
    if (t === 'textarea') return el;
    if (t === 'input') return TEXT_TYPES.test((el.getAttribute('type') || '').toLowerCase()) ? el : null;
    if (el.isContentEditable) {
      let r = el;
      while (r.parentElement && r.parentElement.isContentEditable) r = r.parentElement;
      return r;
    }
    return null;
  }
  function valueOf(el) {
    if (el.isContentEditable) return (el.innerText || '').replace(/ /g, ' ').replace(/\n$/, '');
    const monaco = tagOf(el) === 'textarea' && el.closest('.monaco-editor');
    const lines = monaco && monaco.querySelector('.view-lines');
    if (lines) return lines.innerText.replace(/ /g, ' ');
    return el.value;
  }
  function isPassword(el) { return tagOf(el) === 'input' && (el.getAttribute('type') || '').toLowerCase() === 'password'; }
  function flush(el) {
    const ed = editableOf(el);
    if (!ed) return;
    const v = valueOf(ed);
    const t0 = S.started.get(ed) || 0;
    S.started.delete(ed);
    if (S.recorded.has(ed) && S.recorded.get(ed) === v) return;
    S.recorded.set(ed, v);
    emit({ kind: 'type', targets: locate(ed), value: isPassword(ed) ? '${password}' : v, t0: t0 });
  }

  // ---------- 캡처 고르기 ----------
  let layer = null;
  function box(r, border, fill, events) {
    const d = document.createElement('div');
    d.style.cssText = 'position:fixed;box-sizing:border-box;margin:0;padding:0;' +
      'left:' + r.left + 'px;top:' + r.top + 'px;width:' + r.width + 'px;height:' + r.height + 'px;' +
      'border:' + border + ';background:' + fill + ';pointer-events:' + (events ? 'auto;cursor:crosshair' : 'none') + ';';
    return d;
  }
  function note(text, left, top, dark) {
    const d = document.createElement('div');
    d.textContent = text;
    d.style.cssText = 'position:fixed;left:' + left + 'px;top:' + top + 'px;padding:3px 8px;margin:0;' +
      'font:12px/1.4 sans-serif;color:#ffffff;background:' + (dark ? '#212121' : '#1565c0') + ';' +
      'white-space:nowrap;pointer-events:none;';
    return d;
  }
  function current() {
    let el = S.hover;
    for (let i = 0; el && i < S.depth; i++) el = el.parentElement;
    return el;
  }
  function describe(el, r) {
    const cls = typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/)[0] : '';
    return tagOf(el) + (el.id ? '#' + el.id : cls) + '  ' + Math.round(r.width) + '×' + Math.round(r.height);
  }
  function banner() {
    if (S.pick === 'region') return '캡처 영역: 끌어서 고르세요 · Esc 취소';
    if (S.pick === 'multi') return '캡처(여러 요소): 누를 때마다 더하거나 뺌 · Enter 끝 · ↑ 상위 ↓ 하위 · Esc 취소 · 고름 ' + S.picked.length + '개';
    return '캡처: 찍을 요소를 누르세요 · ↑ 상위 ↓ 하위 · Esc 취소';
  }
  function rect(g) {
    return { left: Math.min(g.x, g.x2), top: Math.min(g.y, g.y2), width: Math.abs(g.x2 - g.x), height: Math.abs(g.y2 - g.y) };
  }
  function draw() {
    if (layer) layer.remove();
    layer = null;
    if (!S.pick) return;
    layer = document.createElement('div');
    layer.setAttribute('data-timesnap', '');
    layer.style.cssText = 'position:fixed;left:0;top:0;width:0;height:0;margin:0;padding:0;z-index:2147483647;pointer-events:none;';
    for (const el of S.picked) layer.appendChild(box(el.getBoundingClientRect(), '2px solid #c62828', 'rgba(198,40,40,0.10)'));
    if (S.pick === 'region') {
      if (TOP) {
        layer.appendChild(box({ left: 0, top: 0, width: innerWidth, height: innerHeight }, 'none', 'rgba(0,0,0,0.06)', true));
        if (S.region) layer.appendChild(box(rect(S.region), '2px solid #c62828', 'rgba(198,40,40,0.10)'));
      }
    } else {
      const el = current();
      if (el) {
        const r = el.getBoundingClientRect();
        layer.appendChild(box(r, '2px solid #1565c0', 'rgba(21,101,192,0.10)'));
        layer.appendChild(note(describe(el, r), Math.max(r.left, 0), Math.max(r.top - 22, 0)));
      }
    }
    if (TOP) layer.appendChild(note(banner(), 8, 8, true));
    (document.body || document.documentElement).appendChild(layer);
  }
  function setPick(mode, spread) {
    S.pick = mode || null;
    S.picked = []; S.hover = null; S.depth = 0; S.region = null;
    if (spread !== false) down({ __ts: 'pick', mode: mode === 'region' ? null : (mode || null) });
    draw();
  }
  function finish() {
    if (S.picked.length) emit({ kind: 'capture', target: S.picked.map(best).join(' & ') });
    down({ __ts: 'done' });
    setPick(null, false);
  }
  function control(what) {
    if (what === 'done') finish(); else setPick(null);
    emit({ kind: 'pick', state: 'end' });
  }
  function request(what) { if (TOP) control(what); else up({ __ts: 'up', what: what }); }
  window.__tsPick = function (mode) {
    if (!mode || mode === 'cancel' || mode === 'done') control(mode === 'done' ? 'done' : 'cancel');
    else setPick(mode);
    return true;
  };
  function choose() {
    const el = current();
    if (!el) return;
    if (S.pick === 'element') { emit({ kind: 'capture', target: best(el) }); request('cancel'); return; }
    const i = S.picked.indexOf(el);
    if (i >= 0) S.picked.splice(i, 1); else S.picked.push(el);
    draw();
  }
  function drag(e) {
    if (e.type === 'mousedown' && e.button === 0) {
      S.region = { x: e.clientX, y: e.clientY, x2: e.clientX, y2: e.clientY };
      draw();
    } else if (e.type === 'mousemove' && S.region) {
      S.region.x2 = e.clientX; S.region.y2 = e.clientY;
      draw();
    } else if (e.type === 'mouseup' && S.region) {
      S.region.x2 = e.clientX; S.region.y2 = e.clientY;
      const r = rect(S.region);
      S.region = null;
      if (r.width >= 4 && r.height >= 4) {
        emit({ kind: 'capture', target: 'region=' + Math.round(r.left + scrollX) + ',' + Math.round(r.top + scrollY) + ',' +
                                        Math.round(r.width) + ',' + Math.round(r.height) });
        request('cancel');
      } else draw();
    }
  }

  // 프레임끼리 주고받기(맨 위로 동작·요청을 올리고, 아래로 고르기 모드를 내림)
  window.addEventListener('message', function (e) {
    const d = e.data;
    if (!d || typeof d !== 'object' || typeof d.__ts !== 'string') return;
    e.stopImmediatePropagation();
    if (d.__ts === 'ev' || d.__ts === 'up') {
      let frame = null;
      for (const f of document.querySelectorAll('iframe, frame')) { if (f.contentWindow === e.source) { frame = f; break; } }
      if (!frame) return;
      if (d.__ts === 'up') { request(d.what); return; }
      d.ev.frames.unshift(best(frame));
      if (TOP) store(d.ev); else up(d);
    } else if (!TOP && e.source === window.parent) {
      if (d.__ts === 'pick') setPick(d.mode);
      else if (d.__ts === 'done') finish();
    }
  }, true);

  // 고르기 중에는 페이지가 마우스·키를 받지 않게 막는다(녹화 처리보다 먼저 등록)
  function stop(e) { e.preventDefault(); e.stopImmediatePropagation(); }
  ['pointerdown', 'pointerup'].forEach(function (type) {
    window.addEventListener(type, function (e) { if (S.pick) e.stopImmediatePropagation(); }, true);
  });
  ['mousedown', 'mouseup', 'click', 'dblclick', 'auxclick', 'contextmenu'].forEach(function (type) {
    window.addEventListener(type, function (e) {
      if (!S.pick) return;
      stop(e);
      if (S.pick === 'region') { if (TOP) drag(e); return; }
      if (type === 'click') {
        if (!S.hover && e.target && e.target.nodeType === 1) S.hover = e.target;
        choose();
      }
    }, true);
  });
  window.addEventListener('mousemove', function (e) {
    if (!S.pick) return;
    e.stopImmediatePropagation();
    if (S.pick === 'region') { if (TOP) drag(e); return; }
    const t = e.target && e.target.nodeType === 1 ? e.target : null;
    if (t && t !== S.hover && !t.closest('[data-timesnap]')) { S.hover = t; S.depth = 0; draw(); }
  }, true);
  window.addEventListener('scroll', function () { if (S.pick) draw(); }, true);
  ['keydown', 'keyup', 'keypress'].forEach(function (type) {
    window.addEventListener(type, function (e) {
      if (!S.pick) return;
      stop(e);
      if (type !== 'keydown') return;
      if (e.key === 'Escape') request('cancel');
      else if (e.key === 'Enter') { if (S.pick === 'multi') request('done'); else if (S.pick === 'element') choose(); }
      else if (e.key === 'ArrowUp') {
        const c = current();
        if (c && c.parentElement && c.parentElement !== document.documentElement) { S.depth++; draw(); }
      } else if (e.key === 'ArrowDown' && S.depth > 0) { S.depth--; draw(); }
    }, true);
  });

  // ---------- 녹화 ----------
  const CLICKY = 'a[href],button,input,select,textarea,label,summary,option,[role=button],[role=link],[role=tab],' +
    '[role=menuitem],[role=menuitemcheckbox],[role=menuitemradio],[role=option],[role=treeitem],[role=checkbox],' +
    '[role=radio],[role=switch],[onclick]';
  function clicked(e) {
    const raw = e.target && e.target.nodeType === 1 ? e.target : (e.target && e.target.parentElement);
    if (!raw || raw.closest('[data-timesnap]')) return null;
    return raw.closest(CLICKY) || raw;
  }
  function skipClick(el) {
    const t = tagOf(el), type = (el.getAttribute('type') || '').toLowerCase();
    if (editableOf(el) || t === 'select' || t === 'option') return true;
    if (t === 'input' && (type === 'checkbox' || type === 'radio')) return true;
    const c = t === 'label' ? el.control : null;
    return !!c && (c.type === 'checkbox' || c.type === 'radio' || !!editableOf(c) || tagOf(c) === 'select');
  }
  window.addEventListener('click', function (e) {
    if (!e.isTrusted || S.pick) return;
    if (e.detail === 0 && Date.now() - S.lastKeys < 500) return;
    const el = clicked(e);
    if (!el) return;
    const act = document.activeElement;
    if (act && act !== el) flush(act);
    if (!skipClick(el)) emit({ kind: 'click', targets: locate(el) });
  }, true);
  window.addEventListener('dblclick', function (e) {
    if (!e.isTrusted || S.pick) return;
    const el = clicked(e);
    if (el && !skipClick(el)) emit({ kind: 'dblclick', targets: locate(el) });
  }, true);
  window.addEventListener('keydown', function (e) {
    if (!e.isTrusted || S.pick || e.key !== 'Enter' || e.isComposing) return;
    const ed = editableOf(e.target) || editableOf(document.activeElement);
    const mod = e.ctrlKey || e.metaKey || e.altKey;
    if (!mod && (!ed || tagOf(ed) !== 'input')) return;
    if (ed) flush(ed);
    let keys = '';
    if (e.ctrlKey) keys += '${KEY_CONTROL}';
    if (e.metaKey) keys += '${KEY_COMMAND}';
    if (e.altKey) keys += '${KEY_ALT}';
    if (e.shiftKey) keys += '${KEY_SHIFT}';
    S.lastKeys = Date.now();
    const target = ed || (e.target && e.target.nodeType === 1 ? e.target : document.body);
    emit({ kind: 'keys', targets: locate(target), value: keys + '${KEY_ENTER}' });
  }, true);
  window.addEventListener('focusin', function (e) {
    const ed = editableOf(e.target);
    if (ed) S.recorded.set(ed, valueOf(ed));
  }, true);
  window.addEventListener('input', function (e) {
    const ed = editableOf(e.target);
    if (ed && !S.started.has(ed)) S.started.set(ed, Date.now());       // 입력을 시작한 때(기다림 계산용)
  }, true);
  window.addEventListener('focusout', function (e) { if (!S.pick) flush(e.target); }, true);
  window.addEventListener('change', function (e) {
    if (S.pick) return;
    const el = e.target;
    if (!el || el.nodeType !== 1) return;
    const t = tagOf(el), type = (el.getAttribute('type') || '').toLowerCase();
    if (t === 'select') {
      const o = el.selectedOptions && el.selectedOptions[0];
      emit({ kind: 'select', targets: locate(el), value: 'label=' + (o ? textOf(o) : '') });
    } else if (t === 'input' && type === 'checkbox') emit({ kind: el.checked ? 'check' : 'uncheck', targets: locate(el) });
    else if (t === 'input' && type === 'radio') emit({ kind: 'click', targets: locate(el) });
    else flush(el);
  }, true);

  if (TOP) {
    if (fromNewDoc) {
      let nav = 'navigate';
      try { const n = performance.getEntriesByType('navigation')[0]; if (n && n.type) nav = n.type; } catch (e) {}
      emit({ kind: 'nav', nav: nav, referrer: document.referrer || '' });
    }
    window.addEventListener('popstate', function () { emit({ kind: 'nav', nav: 'popstate', referrer: '' }); }, true);
    window.addEventListener('pageshow', function (e) {
      if (e.persisted) emit({ kind: 'nav', nav: 'back_forward', referrer: '' });   // 뒤로·앞으로 캐시에서 되살린 문서
    }, true);
  }
}"""


class BrowserClosed(Exception):
    """녹화 브라우저가 닫힘."""


def _now_ms() -> float:
    return time.time() * 1000


class Recorder:
    """녹화 브라우저 하나. 드라이버 조작은 모두 _lock 안에서 한다(녹화 스레드와 화면이 함께 쓰므로)."""

    def __init__(self, driver, listener=None):
        if not hasattr(driver, "execute_cdp_cmd"):
            raise ValueError("녹화는 엣지·크롬에서만 됨")
        self.driver = driver
        self.listener = listener or (lambda kind, data=None: None)
        self.driver_used = ""
        self.recording = False
        self.picking = False
        self.auto_wait = True               # 동작 사이에 걸린 시간을 pause로 넣음
        self.window_count = 0               # 새 창 이름 winN의 마지막 번호(화면이 이미 쓴 번호로 맞춰 둘 수 있음)
        self.frame_path: list[str] = []     # 녹화한 단계 기준으로 지금 들어가 있는 프레임
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._registered: set[str] = set()  # 새 문서 스크립트를 등록한 창
        self._use_log = True
        self._done: set[str] = set()        # 처리한 동작 번호(콘솔 기록과 큐에 같은 동작이 둘 다 옴)
        self._done_order: deque[str] = deque()
        self._history: dict[str, dict] = {}
        self._names: dict[str, str] = {}
        self._stack: list[str] = []
        self._suppress_until = 0.0
        self._last_action_t = 0.0                                   # 브라우저 시각(ms)
        self._last_action: tuple[Command, str, float] | None = None  # (단계, 창, time.monotonic())
        self._recent_clicks: list[tuple[Command, float]] = []
        self._last_added: Command | None = None
        self._last_step_t = 0.0                                     # 마지막으로 녹화한 단계가 끝난 때(ms, 0 = 없음)
        with self._lock:
            self._current = self._first = driver.current_window_handle
            self._known = set(driver.window_handles)
            self._install()

    @classmethod
    def launch(cls, browser: str = "edge", driver_path: str | None = None, profile: str | None = None,
               window: str | None = None, listener=None) -> "Recorder":
        from timesnap import driver as drivers

        web, used = drivers.create(browser, driver_path, False, window, profile, prompt="ignore", console_log=True)
        try:
            recorder = cls(web, listener)
        except Exception:
            web.quit()
            raise
        recorder.driver_used = used
        return recorder

    # ---------- 녹화 스레드 ----------
    def start(self, interval: float = INTERVAL) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, args=(interval,), name="timesnap-recorder", daemon=True)
        self._thread.start()

    def stop(self, quit_browser: bool = True) -> None:
        self._stop.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=10)
        if quit_browser:
            with self._lock:
                try:
                    self.driver.quit()
                except Exception:
                    pass

    @property
    def alive(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def _loop(self, interval: float) -> None:
        while not self._stop.is_set():
            try:
                with self._lock:
                    self._poll()
            except BrowserClosed:
                try:
                    self.driver.quit()                # 맥 크롬은 창을 다 닫아도 남아 프로필을 잡고 있음
                except Exception:
                    pass
                self._notify("closed")
                return
            except UnexpectedAlertPresentException:
                pass                                  # 알림 창이 떠 있는 동안은 기다린다
            except WebDriverException:
                pass                                  # 페이지가 바뀌는 중 등. 다음 차례에 다시
            self._stop.wait(interval)

    # ---------- 화면에서 부르는 것 ----------
    def set_recording(self, on: bool) -> None:
        with self._lock:
            self._drain_quietly()                     # 바꾸기 전 동작은 바꾸기 전 상태로 처리
            self.recording = bool(on)
            self._last_step_t = 0.0                   # 녹화를 켠 뒤 첫 동작 앞에는 기다림을 넣지 않음

    def navigate(self, url: str, record: bool | None = None, target: str | None = None) -> None:
        """url로 이동. 단계에는 target(화면에 적은 그대로, 상대 주소일 수 있음)을 남긴다."""
        with self._lock:
            self._drain_quietly()
            self.driver.get(url)
            self._after_nav(Command("open", target or url), record)

    def back(self, record: bool | None = None) -> None:
        self._move(self.driver.back, "goBack", -1, record)

    def forward(self, record: bool | None = None) -> None:
        self._move(self.driver.forward, "goForward", 1, record)

    def refresh(self, record: bool | None = None) -> None:
        self._move(self.driver.refresh, "refresh", 0, record)

    def pick(self, mode: str | None) -> None:
        """캡처 고르기: element(요소 하나)·multi(여러 요소, Enter 또는 'done'으로 끝)·region(끌어서 영역), None은 취소."""
        if mode not in (*PICK_MODES, "done", None):
            raise ValueError(f"고르기 모드는 {', '.join(PICK_MODES)}, done, None 중 하나: {mode!r}")
        script = "return window.__tsPick ? window.__tsPick(arguments[0]) : null;"
        with self._lock:
            self._drain_quietly()
            self.driver.switch_to.default_content()
            if self.driver.execute_script(script, mode) is None:
                self._install()
                self.driver.execute_script(script, mode)
            self.picking = mode in PICK_MODES

    @contextmanager
    def paused(self):
        """녹화 브라우저에서 단계를 시험할 때. 그동안 생긴 동작은 녹화하지 않고, 끝나면 창·프레임 상태를 다시 맞춘다."""
        with self._lock:
            self._drain_quietly()
            try:
                yield self.driver
            finally:
                self._resync()

    # ---------- 주기 조회 ----------
    def _notify(self, kind: str, data=None) -> None:
        try:
            self.listener(kind, data)
        except Exception:
            pass

    def _add(self, command: Command) -> Command:
        self._last_added = command
        self._notify("add", command)
        return command

    def _handles(self) -> list[str]:
        try:
            handles = self.driver.window_handles
        except WebDriverException as exc:
            if any(word in str(exc).lower() for word in CLOSED_WORDS):
                raise BrowserClosed() from exc
            raise
        except Exception as exc:                      # 드라이버 프로세스가 없어짐(연결 오류)
            raise BrowserClosed() from exc
        if not handles:
            raise BrowserClosed()
        return handles

    def _poll(self) -> None:
        handles = self._handles()
        self._process(self._log_events())             # 닫힌 창·떠난 페이지의 동작도 여기로 온다
        if self._current not in handles:
            self._window_closed(handles)
        new = [h for h in handles if h not in self._known]
        if new:
            self._drain()                             # 새 창을 연 클릭을 먼저 받는다
            for handle in new:
                self._window_opened(handle, handles)
        self._known = set(handles)
        self._drain()

    def _log_events(self) -> list[dict]:
        if not self._use_log:
            return []
        try:
            entries = self.driver.get_log("browser")
        except UnexpectedAlertPresentException:
            raise
        except Exception:
            self._use_log = False                     # 콘솔 기록을 못 읽는 브라우저는 큐만 쓴다
            return []
        events = []
        for entry in entries:
            message = str(entry.get("message") or "")
            start = message.find('"' + LOG_MARK)
            if start < 0:
                continue
            try:
                text, _ = json.JSONDecoder().raw_decode(message[start:])
                events.append(json.loads(text[len(LOG_MARK):]))
            except ValueError:
                continue
        return events

    def _take(self) -> list[dict] | None:
        result = self.driver.execute_script("return window.__tsTake ? window.__tsTake() : null;")
        return None if result is None else list(result.get("events") or [])

    def _drain(self) -> None:
        events = self._take()
        if events is None:
            self._install()
            return
        self._process(events)

    def _drain_quietly(self) -> None:
        try:
            self._process(self._log_events())
            self._drain()
        except WebDriverException:
            pass

    def _install(self) -> None:
        handle = self._current
        if handle not in self._registered:
            source = f"({RECORDER_JS})(true);"
            try:
                self.driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument",
                                            {"source": source, "runImmediately": True})
            except WebDriverException:
                self.driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": source})
            self._registered.add(handle)
            self._suppress_until = _now_ms() + SUPPRESS_MS
        try:
            self.driver.execute_script(f"({RECORDER_JS})(false);")
        except WebDriverException:
            pass

    # ---------- 동작 → 단계 ----------
    def _fresh(self, event: dict) -> bool:
        """처음 보는 동작이면 True. 같은 창에서 연 팝업은 큐를 복사해 받으므로 큐끼리도 겹칠 수 있다."""
        key = str(event.get("id") or "")
        if not key:
            return True
        if key in self._done:
            return False
        self._done.add(key)
        self._done_order.append(key)
        if len(self._done_order) > 5000:
            self._done.discard(self._done_order.popleft())
        return True

    def _process(self, events: list[dict]) -> None:
        for event in sorted(events, key=lambda e: e.get("t") or 0):
            if not self._fresh(event):
                continue
            try:
                self._event(event)
            except Exception as exc:
                self._notify("error", f"녹화 처리 오류: {type(exc).__name__}: {exc}")

    def _event(self, event: dict) -> None:
        kind, t = event.get("kind"), float(event.get("t") or 0)
        frames = [str(f) for f in event.get("frames") or []]
        if kind == "pick":
            self.picking = False
            self._notify("pickend")
            return
        if kind == "nav":
            self._nav(event, t)
            return
        if not frames:
            self._seen(event.get("url") or "")
        if kind == "capture":
            self._wait_before(t)
            self._frames(frames)
            self._add(Command("capture", str(event.get("target") or "")))
            self._last_step_t = t
            return
        name = ACTIONS.get(kind)
        locators = [str(pair[0]) for pair in event.get("targets") or [] if pair]
        if not self.recording or not name or not locators:
            return
        value = str(event.get("value") or "")
        last = self._last_added
        if name == "type" and last is not None and last.command == "type" and last.target == locators[0]:
            last.value = value                        # 같은 칸을 다시 고친 것은 한 단계로
            self._notify("change", last)
            self._last_step_t = t
            return
        self._wait_before(float(event.get("t0") or t) if name == "type" else t)   # 입력은 치기 시작한 때까지
        self._frames(frames)
        if name == "doubleClick":
            for command, at in self._recent_clicks:
                if command.target == locators[0] and t - at < 1000:
                    self._notify("remove", command)
            self._recent_clicks = []
        command = self._add(Command(name, locators[0], value, targets=locators))
        self._last_step_t = t
        if name == "click":
            self._recent_clicks = [(c, at) for c, at in self._recent_clicks if t - at < 1000] + [(command, t)]
        if name != "type":
            self._last_action_t = t
            self._last_action = (command, self._current, time.monotonic())

    def _wait_before(self, start: float) -> None:
        """앞 단계가 끝난 뒤 이 동작을 시작하기까지 걸린 시간을 pause로 넣는다. 실행이 사람보다 빨라 생기는 실패를 막는다."""
        if not (self.recording and self.auto_wait and self._last_step_t):
            return
        gap = start - self._last_step_t
        if gap >= AUTO_WAIT_MIN_MS:
            ms = int(round(gap / 100.0)) * 100
            self._add(Command("pause", "", str(ms), comment=f"{ms / 1000:g}초 기다림(녹화)"))

    def _frames(self, frames: list[str]) -> None:
        if frames == self.frame_path:
            return
        depth = len(self.frame_path)
        if frames[:depth] == self.frame_path:
            rest = frames[depth:]
        else:
            self._add(Command("selectFrame", "relative=top"))
            rest = frames
        for locator in rest:
            self._add(Command("selectFrame", locator))
        self.frame_path = list(frames)

    def _nav(self, event: dict, t: float) -> None:
        url, nav = str(event.get("url") or ""), str(event.get("nav") or "")
        if nav != "popstate" and self.picking:        # 새 문서에는 고르기 모드가 없음
            self.picking = False
            self._notify("pickend")
        if not self.recording or t <= self._suppress_until or t - self._last_action_t < NAV_AFTER_ACTION_MS:
            self._seen(url)
            return
        history = self._hist()
        urls, index = history["urls"], history["index"]
        if nav == "reload":
            command = Command("refresh")
        elif nav in ("back_forward", "popstate"):
            if index > 0 and urls[index - 1] == url:
                command, history["index"] = Command("goBack"), index - 1
            elif index + 1 < len(urls) and urls[index + 1] == url:
                command, history["index"] = Command("goForward"), index + 1
            elif nav == "popstate":
                self._seen(url)
                return
            else:
                command = Command("open", url)
                self._seen(url)
        elif nav == "navigate" and not event.get("referrer"):
            command = Command("open", url)
            self._seen(url)
        else:
            self._seen(url)                           # 페이지 스크립트가 옮긴 것
            return
        self._add(command)
        self._last_step_t = t
        self.frame_path = []

    def _hist(self) -> dict:
        return self._history.setdefault(self._current, {"urls": [], "index": -1})

    def _seen(self, url: str) -> None:
        history = self._hist()
        urls, index = history["urls"], history["index"]
        if not url or (index >= 0 and urls[index] == url):
            return
        del urls[index + 1:]
        urls.append(url)
        history["index"] = len(urls) - 1

    def _current_url(self) -> str:
        try:
            return self.driver.current_url
        except WebDriverException:
            return ""

    def _after_nav(self, command: Command, record: bool | None) -> None:
        self._suppress_until = _now_ms() + SUPPRESS_MS
        self.frame_path = []
        url = self._current_url()
        history = self._hist()
        if command.command == "open" or history["index"] < 0:
            self._seen(url)
        elif url:
            history["urls"][history["index"]] = url
        if self.recording if record is None else record:
            self._add(command)
            self._last_step_t = _now_ms()             # 이동은 페이지가 다 뜬 뒤부터 잼

    def _move(self, action, name: str, step: int, record: bool | None) -> None:
        with self._lock:
            self._drain_quietly()
            action()
            history = self._hist()
            if 0 <= history["index"] + step < len(history["urls"]):
                history["index"] += step
            self._after_nav(Command(name), record)

    # ---------- 창 ----------
    def _ref(self, handle: str, handles: list[str]) -> str:
        if handle == self._first:
            return "win_ser_local"
        name = self._names.get(handle)
        return f"handle=${{{name}}}" if name else f"win_ser_{handles.index(handle)}"

    def _window_opened(self, handle: str, handles: list[str]) -> None:
        if self.recording:
            last = self._last_action
            if (last and last[1] == self._current and time.monotonic() - last[2] < 5
                    and last[0].command in ("click", "doubleClick", "sendKeys") and not last[0].opens_window):
                self.window_count += 1
                name = f"win{self.window_count}"
                last[0].opens_window, last[0].window_handle_name = True, name
                self._notify("change", last[0])
                self._names[handle] = name
            self._add(Command("selectWindow", self._ref(handle, handles)))
        self._stack.append(self._current)
        self.driver.switch_to.window(handle)
        self._current = handle
        self.frame_path = []
        self._install()

    def _window_closed(self, handles: list[str]) -> None:
        closed, target = self._current, None
        while self._stack:
            candidate = self._stack.pop()
            if candidate in handles:
                target = candidate
                break
        if target is None:
            target = self._first if self._first in handles else handles[0]
        if self.recording:
            last = self._last_action
            by_page = bool(last and last[1] == closed and time.monotonic() - last[2] < 2)
            if not by_page:                           # 페이지가 스스로 닫은 창이면 close를 넣지 않음
                self._add(Command("close"))
            self._add(Command("selectWindow", self._ref(target, handles)))
        self.driver.switch_to.window(target)
        self._current = target
        self.frame_path = []
        self._known.discard(closed)

    def _resync(self) -> None:
        try:
            handles = self._handles()
        except BrowserClosed:
            return
        try:
            current = self.driver.current_window_handle
        except WebDriverException:
            current = None
        if current not in handles:
            current = self._first if self._first in handles else handles[0]
            self.driver.switch_to.window(current)
        try:
            self.driver.switch_to.default_content()
            self._current, self._known = current, set(handles)
            self._install()
            for event in (self._take() or []) + self._log_events():      # 시험하며 생긴 동작은 버린다
                self._fresh(event)
            self._history[current] = {"urls": [self._current_url()], "index": 0}
        except WebDriverException:
            pass
        self._suppress_until = _now_ms() + SUPPRESS_MS
        self._last_step_t = 0.0                       # 시험한 동안은 기다림으로 세지 않음
        self.frame_path = []
