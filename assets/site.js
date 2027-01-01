// Static page controls. Configuration and design data stay in this browser.
'use strict';
const language = document.querySelector('.language');
const docs = document.querySelector('.docs');
const packGuide = document.querySelector('.pack-guide');
const englishPackGuide = packGuide.href;
const versionGuide = document.querySelector('.version-guide');
const englishVersionGuide = versionGuide.href;
const flow = document.querySelector('.flow');
const lever = flow.querySelector('button');
const labels = [...document.querySelectorAll('[data-ko]')];
for (const label of labels) label.dataset.en = label.textContent;
function setLanguage(lang) {
  const ko = lang === 'ko';
  document.documentElement.lang = lang;
  for (const label of labels) label.textContent = label.dataset[lang];
  for (const choice of language.querySelectorAll('span')) choice.classList.toggle('chosen', choice.lang === lang);
  language.ariaLabel = ko ? 'Switch to English' : '한국어로 전환';
  lever.ariaLabel = ko ? '레드스톤 레버' : 'Redstone lever';
  docs.href = 'https://github.com/Protocol314/MC-Agent-Server' + (ko ? '/blob/main/docs/quickstart-ko.md' : '#quick-start');
  packGuide.href = ko ? docs.href + '#모드팩-자동-설치와-호환성-검사' : englishPackGuide;
  versionGuide.href = ko ? docs.href + '#버전-선택' : englishVersionGuide;
}
const initialLanguage = new URLSearchParams(location.search).get('lang');
if (initialLanguage === 'ko' || (!initialLanguage && navigator.language.startsWith('ko'))) setLanguage('ko');
language.onclick = () => {
  setLanguage(document.documentElement.lang === 'ko' ? 'en' : 'ko');
  mapEditor.translate();
  operationsEditor.translate();
};
const example = document.getElementById('example');
const editor = example.querySelector('.map-editor');
for (const panel of document.querySelectorAll('.console')) {
  const button = document.createElement('button');
  button.className = 'copy';
  button.append(document.getElementById('copy-label').content.cloneNode(true));
  const label = button.querySelector('span');
  label.dataset.en = 'Copy';
  label.dataset.ko = '복사';
  label.textContent = label.dataset[document.documentElement.lang];
  let timer;
  const resetCopy = () => { label.textContent = label.dataset[document.documentElement.lang]; };
  if (panel.classList.contains('config')) {
    example.addEventListener('input', resetCopy);
    editor.addEventListener('click', event => {
      if (event.target.closest('button')) resetCopy();
    });
  }
  button.onclick = async () => {
    const code = panel.querySelector('pre code');
    const text = code.textContent;
    const ko = document.documentElement.lang === 'ko';
    try {
      await navigator.clipboard.writeText(text);
      if (text !== code.textContent) return;
      label.textContent = ko ? '복사됨' : 'Copied';
    } catch {
      if (text !== code.textContent) return;
      const range = document.createRange();
      range.selectNodeContents(code);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      label.textContent = ko ? '직접 복사' : 'Copy manually';
    }
    clearTimeout(timer);
    timer = setTimeout(resetCopy, 1800);
  };
  panel.querySelector('.console-head').append(button);
  labels.push(label);
}
const mapEditor = MCMapEditor(example);
const operationsEditor = MCOperations.mount(document.getElementById('scenarios'),mapEditor.open);
function replay() {
  lever.setAttribute('aria-pressed', 'true');
  flow.classList.remove('running','off');
  void flow.offsetWidth;
  flow.classList.add('running');
}
lever.onclick = () => {
  if (flow.classList.contains('off')) return replay();
  flow.classList.remove('running');
  flow.classList.add('off');
  lever.setAttribute('aria-pressed', 'false');
};
document.querySelector('.replay').onclick = replay;
flow.lastElementChild.querySelector('.item').onanimationend = () => flow.classList.remove('running');
const links = document.querySelectorAll('nav a');
function syncNav() {
  for (const link of links) link.classList.toggle('active', link.hash === (location.hash || '#overview'));
}
window.addEventListener('hashchange', syncNav);
syncNav();
