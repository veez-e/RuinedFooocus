css = """
:root {
  color-scheme: dark;
  --rf-bg: #060e1a;
  --rf-chrome: #050d19;
  --rf-workspace: #09111c;
  --rf-rail: #0c141f;
  --rf-panel: #111a26;
  --rf-panel-raised: #131c28;
  --rf-field: #0c1521;
  --rf-field-hover: #121e2b;
  --rf-border: #263343;
  --rf-border-soft: #1b2735;
  --rf-text: #d7dbe2;
  --rf-text-muted: #9aa3b1;
  --rf-text-faint: #7f8b9b;
  --rf-accent: #f06400;
  --rf-accent-fill: #d15400;
  --rf-accent-hover: #e85c00;
  --rf-success: #35c759;
  --rf-focus-ring: rgba(240, 100, 0, 0.28);
  --rf-nav-width: 104px;
  --rf-topbar-height: 44px;
  --rf-statusbar-height: 38px;
}

html,
body {
  margin: 0 !important;
  min-width: 320px;
  min-height: 100%;
  overflow-x: hidden;
  background: var(--rf-bg) !important;
  color: var(--rf-text) !important;
  font-family: Inter, "Segoe UI", ui-sans-serif, system-ui, sans-serif !important;
  font-size: 13px !important;
}

.gradio-container {
  width: 100% !important;
  max-width: none !important;
  min-height: 100dvh !important;
  margin: 0 !important;
  padding: 0 !important;
  background: var(--rf-bg) !important;
  color: var(--rf-text) !important;
}

.gradio-container > .main > .wrap,
.gradio-container > .main > .wrap > .contain {
  width: 100% !important;
  max-width: none !important;
  min-height: 100dvh !important;
  margin: 0 !important;
  padding: 0 !important;
  background: var(--rf-bg) !important;
}

.gradio-container > .main {
  width: 100% !important;
  max-width: none !important;
  min-height: 100dvh !important;
  margin: 0 !important;
  padding: 0 !important;
}

.gradio-container footer,
.built-with,
.footer {
  display: none !important;
}

#rf-app-shell {
  box-sizing: border-box;
  width: calc(100vw - var(--rf-nav-width)) !important;
  min-height: 100dvh !important;
  margin-left: var(--rf-nav-width) !important;
  padding-top: var(--rf-topbar-height) !important;
  padding-bottom: var(--rf-statusbar-height) !important;
  background: var(--rf-workspace) !important;
}

#rf-topbar {
  position: fixed;
  inset: 0 0 auto 0;
  z-index: 80;
  height: var(--rf-topbar-height);
  min-height: var(--rf-topbar-height);
  padding: 0 !important;
  border: 0 !important;
  border-bottom: 1px solid var(--rf-border-soft) !important;
  background: var(--rf-chrome) !important;
}

.studio-topbar {
  display: grid;
  grid-template-columns: minmax(260px, 1fr) auto minmax(260px, 1fr);
  align-items: center;
  height: 100%;
  padding: 0 20px;
  box-sizing: border-box;
  color: var(--rf-text-muted);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

.studio-brand,
.studio-runtime,
.studio-health {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.studio-brand strong {
  color: var(--rf-text);
  font-size: 13px;
  letter-spacing: 0.01em;
}

.studio-runtime {
  justify-content: center;
}

.studio-health {
  justify-content: flex-end;
}

.studio-runtime span + span,
.studio-health span + span,
.studio-brand span {
  padding-left: 12px;
  border-left: 1px solid var(--rf-border);
}

.studio-ready {
  color: var(--rf-success);
  font-weight: 600;
}

#rf-statusbar {
  position: fixed;
  inset: auto 0 0 var(--rf-nav-width);
  z-index: 75;
  height: var(--rf-statusbar-height);
  min-height: var(--rf-statusbar-height);
  width: auto !important;
  padding: 0 !important;
  border: 0 !important;
  border-top: 1px solid var(--rf-border-soft) !important;
  background: var(--rf-chrome) !important;
}

#rf-statusbar .prose {
  width: 100% !important;
  max-width: none !important;
  height: 100% !important;
  margin: 0 !important;
}

.studio-engine {
  display: flex !important;
  align-items: center;
  gap: 22px;
  height: 100%;
  padding: 0 20px;
  box-sizing: border-box;
  overflow: hidden;
  color: var(--rf-text-faint);
  font-size: 11px;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.studio-engine strong {
  margin-right: 6px;
  color: var(--rf-text-muted);
  font-weight: 600;
}

#rf-primary-nav {
  position: fixed !important;
  inset: var(--rf-topbar-height) auto var(--rf-statusbar-height) 0 !important;
  z-index: 70;
  display: flex !important;
  flex-direction: column !important;
  gap: 8px !important;
  width: var(--rf-nav-width) !important;
  min-width: var(--rf-nav-width) !important;
  height: calc(100dvh - var(--rf-topbar-height) - var(--rf-statusbar-height)) !important;
  min-height: calc(100dvh - var(--rf-topbar-height) - var(--rf-statusbar-height)) !important;
  padding: 18px 12px !important;
  box-sizing: border-box;
  border: 0 !important;
  border-right: 1px solid var(--rf-border-soft) !important;
  background: var(--rf-rail) !important;
}

#rf-primary-nav .rf-tab-menu {
  display: flex !important;
  flex-direction: column !important;
  gap: 8px !important;
  width: 100% !important;
  height: auto !important;
  min-height: 0 !important;
  padding: 0 !important;
  overflow: visible !important;
}

#rf-primary-nav > .rf-tab-runtime,
#rf-primary-nav > .overflow-menu,
#rf-inspector-tabs > .rf-tab-runtime,
#rf-inspector-tabs > .overflow-menu {
  display: none !important;
}

#rf-primary-nav button {
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
  width: 100% !important;
  min-height: 58px !important;
  padding: 10px 6px !important;
  border: 1px solid transparent !important;
  border-radius: 5px !important;
  background: transparent !important;
  color: var(--rf-text-muted) !important;
  font-size: 12px !important;
  font-weight: 500 !important;
  line-height: 1.2 !important;
  text-align: center !important;
}

#rf-primary-nav button:hover {
  border-color: var(--rf-border) !important;
  background: var(--rf-field-hover) !important;
  color: var(--rf-text) !important;
}

#rf-primary-nav button.selected,
#rf-primary-nav button[aria-selected="true"] {
  border-color: var(--rf-border) !important;
  border-left-color: var(--rf-accent) !important;
  background: var(--rf-panel-raised) !important;
  color: var(--rf-accent) !important;
}

#rf-workspace {
  display: grid !important;
  grid-template-columns: minmax(680px, 1fr) minmax(340px, 372px) !important;
  gap: 16px !important;
  box-sizing: border-box;
  width: calc(100% - var(--rf-nav-width)) !important;
  height: calc(100dvh - var(--rf-topbar-height) - var(--rf-statusbar-height)) !important;
  min-height: calc(100dvh - var(--rf-topbar-height) - var(--rf-statusbar-height)) !important;
  max-height: calc(100dvh - var(--rf-topbar-height) - var(--rf-statusbar-height)) !important;
  margin: var(--rf-topbar-height) 0 0 var(--rf-nav-width) !important;
  padding: 22px 20px 20px 18px !important;
  overflow: hidden;
  background: var(--rf-workspace) !important;
}

#rf-canvas-column,
#rf-inspector {
  min-width: 0 !important;
  min-height: 0 !important;
  margin: 0 !important;
  padding: 0 !important;
  align-self: stretch !important;
  height: 100% !important;
}

#rf-canvas-column {
  gap: 12px !important;
  flex-wrap: nowrap !important;
  max-height: 100% !important;
  overflow: auto !important;
  scrollbar-color: var(--rf-border) transparent;
}

#rf-inspector {
  align-self: stretch;
  max-height: 100% !important;
  overflow: auto !important;
  border: 1px solid var(--rf-border-soft) !important;
  border-radius: 5px !important;
  background: var(--rf-panel) !important;
  scrollbar-color: var(--rf-border) transparent;
}

#rf-inspector-tabs {
  position: sticky !important;
  top: 0;
  z-index: 8;
  padding: 0 10px !important;
  border: 0 !important;
  border-bottom: 1px solid var(--rf-border-soft) !important;
  background: var(--rf-panel) !important;
}

#rf-inspector-tabs .rf-tab-menu {
  display: grid !important;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 0 !important;
  width: 100% !important;
  height: 48px !important;
  padding: 0 !important;
  overflow: visible !important;
}

#rf-inspector-tabs button {
  min-width: 0 !important;
  padding: 14px 4px 12px !important;
  border: 0 !important;
  border-bottom: 2px solid transparent !important;
  border-radius: 0 !important;
  background: transparent !important;
  color: var(--rf-text-muted) !important;
  font-size: 13px !important;
  font-weight: 500 !important;
}

#rf-inspector-tabs button.selected,
#rf-inspector-tabs button[aria-selected="true"] {
  border-bottom-color: var(--rf-accent) !important;
  color: var(--rf-accent) !important;
}

.rf-panel,
#rf-composer,
#rf-result-strip,
#main_view,
#rf-inpaint-editor {
  border: 1px solid var(--rf-border-soft) !important;
  border-radius: 5px !important;
  background: var(--rf-panel) !important;
  box-shadow: none !important;
}

#main_view,
#rf-inpaint-editor {
  width: 100% !important;
  flex: 0 0 526px !important;
  height: 526px !important;
  min-height: 526px !important;
  max-height: 526px !important;
  overflow: hidden !important;
}

#main_view img,
#rf-inpaint-editor img {
  width: 100% !important;
  height: 100% !important;
  object-fit: contain !important;
  background: #050b13 !important;
}

#rf-result-strip {
  flex: 0 0 89px !important;
  min-height: 89px !important;
  max-height: 89px !important;
  padding: 8px !important;
  overflow-x: auto !important;
  overflow-y: hidden !important;
}

#rf-result-strip .grid-wrap,
#rf-result-strip .grid-container {
  display: grid !important;
  grid-auto-flow: column !important;
  grid-auto-columns: 104px !important;
  grid-template-columns: none !important;
  gap: 10px !important;
  height: 76px !important;
}

#rf-result-strip button,
#rf-result-strip .thumbnail-item {
  height: 76px !important;
  overflow: hidden !important;
  border: 1px solid var(--rf-border) !important;
  border-radius: 4px !important;
  background: var(--rf-field) !important;
}

#rf-result-strip button.selected,
#rf-result-strip .thumbnail-item.selected {
  border: 2px solid var(--rf-accent) !important;
}

#rf-composer,
.rf-composer {
  flex: 0 0 261px !important;
  height: 261px !important;
  min-height: 261px !important;
  max-height: 261px !important;
  gap: 8px !important;
  padding: 14px !important;
}

#rf-composer > .styler,
.rf-composer > .styler {
  border: 0 !important;
  background: var(--rf-panel) !important;
}

.rf-composer-heading {
  align-items: center !important;
  justify-content: space-between !important;
  min-height: 30px !important;
}

.rf-composer-heading .prose,
.rf-composer-heading p {
  margin: 0 !important;
}

.rf-status-chip {
  display: inline-flex;
  align-items: center;
  min-height: 20px;
  margin-left: 6px;
  padding: 0 7px;
  border: 1px solid #244d34;
  border-radius: 4px;
  color: var(--rf-success);
  font-size: 10px;
  font-weight: 600;
  vertical-align: middle;
}

.rf-muted,
.rf-muted p,
.rf-enhance-status,
.rf-compatibility-note {
  margin: 0 !important;
  color: var(--rf-text-faint) !important;
  font-size: 11px !important;
}

.rf-prompt-row {
  display: grid !important;
  grid-template-columns: minmax(0, 1fr) 180px !important;
  gap: 12px !important;
  align-items: stretch !important;
}

#rf-prompt-input textarea {
  min-height: 82px !important;
  padding: 12px !important;
  resize: vertical !important;
  color: var(--rf-text) !important;
  font-size: 13px !important;
  line-height: 1.5 !important;
}

#rf-action-group {
  display: grid !important;
  grid-template-rows: 1fr 1fr;
  gap: 10px !important;
  padding: 0 !important;
  border: 0 !important;
  background: transparent !important;
}

#rf-action-group > .styler {
  padding: 0 !important;
  border: 0 !important;
  background: transparent !important;
}

#generate,
#rf-stop {
  min-height: 48px !important;
  border-radius: 4px !important;
  font-size: 15px !important;
  font-weight: 650 !important;
}

#generate {
  border-color: var(--rf-accent) !important;
  background: var(--rf-accent-fill) !important;
  color: #ffffff !important;
}

#generate:hover {
  background: var(--rf-accent-hover) !important;
}

#rf-stop {
  border-color: var(--rf-border) !important;
  background: var(--rf-field) !important;
  color: var(--rf-text) !important;
}

#rf-negative-row {
  display: grid !important;
  grid-template-columns: minmax(0, 1fr) !important;
  gap: 12px !important;
}

#rf-negative-row textarea {
  min-height: 44px !important;
}

#rf-enhance-prompt {
  flex: 0 0 148px !important;
  width: auto !important;
  min-width: 132px !important;
  max-width: 148px !important;
  border-color: var(--rf-border) !important;
  background: var(--rf-field) !important;
  color: var(--rf-text) !important;
}

#rf-enhance-prompt:hover {
  border-color: var(--rf-accent) !important;
  color: var(--rf-accent) !important;
}

#rf-inspector > .tabs,
#rf-inspector > div,
#rf-compose-tab,
#rf-model-tab,
#rf-style-tab,
#rf-advanced-tab {
  background: var(--rf-panel) !important;
}

#rf-inspector .tabitem,
#rf-inspector [role="tabpanel"] {
  padding: 12px !important;
  background: var(--rf-panel) !important;
}

#rf-inspector .secondary-wrap,
#rf-inspector .wrap-inner,
#rf-inspector .container,
#rf-composer .secondary-wrap,
#rf-composer .wrap-inner,
#rf-composer .container {
  border-color: var(--rf-border) !important;
  background: transparent !important;
  box-shadow: none !important;
}

#rf-inspector .wrap,
#rf-composer .wrap {
  border-color: var(--rf-border) !important;
  background: var(--rf-field) !important;
  box-shadow: none !important;
}

#rf-inspector .form,
#rf-inspector .block,
#rf-inspector .panel,
#rf-inspector .group,
#rf-composer .form,
#rf-composer .block,
#rf-composer .panel,
#rf-composer .group,
.rf-composer .form,
.rf-composer .block,
.rf-composer .panel,
.rf-composer .group {
  border-color: var(--rf-border-soft) !important;
  background: var(--rf-panel) !important;
  box-shadow: none !important;
}

input,
textarea,
select,
.gr-input,
.gr-box,
[data-testid="textbox"] {
  border-color: var(--rf-border) !important;
  border-radius: 4px !important;
  background: var(--rf-field) !important;
  color: var(--rf-text) !important;
  box-shadow: none !important;
}

input:hover,
textarea:hover,
select:hover {
  background: var(--rf-field-hover) !important;
}

input:focus,
textarea:focus,
select:focus,
button:focus-visible {
  outline: 2px solid var(--rf-focus-ring) !important;
  outline-offset: 1px !important;
}

label,
.label-wrap,
.block-label,
.form label span {
  color: var(--rf-text-muted) !important;
  font-size: 12px !important;
  font-weight: 500 !important;
}

button,
.gr-button {
  border-color: var(--rf-border) !important;
  border-radius: 4px !important;
  background: var(--rf-field) !important;
  color: var(--rf-text) !important;
  box-shadow: none !important;
}

button:hover,
.gr-button:hover {
  border-color: #3a4b60 !important;
  background: var(--rf-field-hover) !important;
}

.refresh_button {
  border: 1px solid var(--rf-border) !important;
  background: var(--rf-field) !important;
  font-size: 12px !important;
  box-shadow: none !important;
}

.loader-container {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 30px;
  color: var(--rf-text-muted);
  white-space: nowrap;
}

.progress-container {
  flex: 1;
  margin: 0;
}

progress {
  appearance: none;
  width: 100%;
  height: 4px;
  border: 0;
  border-radius: 2px;
  overflow: hidden;
  background: var(--rf-border);
}

progress::-webkit-progress-bar {
  background: var(--rf-border);
}

progress::-webkit-progress-value,
progress::-moz-progress-bar {
  background: var(--rf-accent);
}

.progress-bar > .generating,
.hint-container > .generating {
  display: none !important;
}

.progress-bar {
  height: 30px !important;
}

.hint-container {
  max-height: 120px !important;
  overflow: auto !important;
  color: var(--rf-text-faint) !important;
  font-size: 11px !important;
}

.json-container {
  height: 560px;
  overflow: auto !important;
}

.type_small_row {
  min-height: 100px !important;
}

.scroll-hide {
  resize: auto !important;
}

.element1 {
  opacity: 0.01;
}

#inpaint_sketch {
  z-index: 5;
  overflow: auto !important;
  resize: auto;
  background: var(--rf-panel) !important;
}

@media (max-width: 1279px) {
  #rf-primary-nav {
    width: 80px !important;
    min-width: 80px !important;
  }

  #rf-workspace {
    grid-template-columns: minmax(520px, 1fr) 340px !important;
    width: calc(100% - 80px) !important;
    margin-left: 80px !important;
    padding: 16px !important;
  }

  #rf-statusbar {
    left: 80px !important;
  }

  .studio-runtime {
    display: none;
  }

  .studio-topbar {
    grid-template-columns: 1fr 1fr;
  }
}

@media (max-width: 1023px) {
  #rf-primary-nav {
    width: 64px !important;
    min-width: 64px !important;
    padding: 12px 7px !important;
  }

  #rf-primary-nav button {
    min-height: 50px !important;
    padding: 7px 3px !important;
    font-size: 10px !important;
  }

  #rf-workspace {
    display: flex !important;
    flex-direction: column !important;
    height: auto !important;
    max-height: none !important;
    width: calc(100% - 64px) !important;
    margin-left: 64px !important;
    overflow: visible !important;
  }

  #rf-statusbar {
    left: 64px !important;
  }

  #rf-canvas-column,
  #rf-inspector {
    width: 100% !important;
    max-height: none !important;
    overflow: visible !important;
  }

  #main_view,
  #rf-inpaint-editor {
    min-height: 420px !important;
  }
}

@media (max-width: 767px) {
  #rf-app-shell {
    width: 100vw !important;
    margin-left: 0 !important;
  }

  #rf-primary-nav {
    inset: auto 0 0 0 !important;
    display: block !important;
    width: 100vw !important;
    min-width: 100vw !important;
    height: 56px !important;
    min-height: 56px !important;
    padding: 4px 8px !important;
    border: 0 !important;
    border-top: 1px solid var(--rf-border-soft) !important;
  }

  #rf-topbar {
    height: 50px !important;
    min-height: 50px !important;
  }

  #rf-primary-nav .rf-tab-menu {
    display: grid !important;
    grid-template-columns: repeat(6, minmax(0, 1fr)) !important;
    gap: 4px !important;
    height: 100% !important;
  }

  #rf-primary-nav button {
    min-height: 46px !important;
  }

  #rf-statusbar {
    display: none !important;
  }

  .studio-topbar {
    display: flex;
    justify-content: space-between;
    padding: 0 12px;
  }

  .studio-health span + span,
  .studio-brand span {
    display: none;
  }

  #rf-workspace {
    gap: 12px !important;
    min-height: auto !important;
    width: 100% !important;
    margin: 50px 0 56px 0 !important;
    padding: 10px !important;
  }

  #main_view,
  #rf-inpaint-editor {
    flex-basis: 48dvh !important;
    min-height: 300px !important;
    height: 48dvh !important;
    max-height: none !important;
  }

  #rf-result-strip {
    min-height: 84px !important;
    max-height: 84px !important;
  }

  .rf-prompt-row {
    display: flex !important;
    flex-direction: column !important;
  }

  #rf-action-group {
    grid-template-columns: 1fr 1fr !important;
    grid-template-rows: 56px !important;
  }

  #generate,
  #rf-stop {
    min-height: 56px !important;
  }

  #rf-inspector-tabs {
    overflow-x: auto !important;
    grid-template-columns: repeat(5, minmax(92px, 1fr)) !important;
  }
}
"""
progress_html = """
<div class="loader-container">
  <div class="progress-container">
    <progress value="*number*" max="100"></progress>
  </div>
  <span>*text*</span>
</div>
"""
scripts = """
function generate_shortcut(){
  document.addEventListener('keydown', (e) => {
    let handle = 'none';
    if (e.key !== undefined) {
      if ((e.key === 'Enter' && e.ctrlKey)) handle = 'run';
    } else if (e.keyCode !== undefined) {
      if ((e.keyCode === 13 && e.ctrlKey)) handle = 'run';
    }
    if (handle == 'run') {
      const button = document.getElementById('generate');
      if (button) button.click();
      e.preventDefault();
    }
  });
}
generate_shortcut();

function click_studio_runtime_tab(wrapper, label){
  if (!wrapper) return;
  const menu = wrapper.querySelector('.rf-tab-menu');
  const target = Array.from(wrapper.querySelectorAll('button')).find((candidate) =>
    (!menu || !menu.contains(candidate)) &&
    (candidate.textContent || '').trim() === label
  );
  if (target) target.click();
}

function ensure_primary_shortcuts(wrapper, menu){
  if (!wrapper || !menu) return;
  const chatButton = Array.from(menu.querySelectorAll('button')).find((button) =>
    (button.textContent || '').trim() === 'Chat'
  );
  const shortcuts = [
    {label: 'Character', inspector: 'Model'},
    {label: 'Inpaint', inspector: 'Advanced'},
  ];

  for (const shortcut of shortcuts) {
    let button = Array.from(menu.querySelectorAll('button')).find((candidate) =>
      (candidate.textContent || '').trim() === shortcut.label
    );
    if (button) continue;

    button = document.createElement('button');
    button.type = 'button';
    button.textContent = shortcut.label;
    button.className = 'rf-nav-shortcut';
    button.dataset.rfBridge = 'true';
    button.addEventListener('click', () => {
      window.rfPrimaryMode = shortcut.label.toLowerCase();
      if (shortcut.label !== 'Inpaint') {
        const currentInpaint = document.querySelector('#rf-inpaint-toggle input[type="checkbox"]');
        if (currentInpaint && currentInpaint.checked) currentInpaint.click();
      }
      click_studio_runtime_tab(wrapper, 'Create');
      window.setTimeout(() => {
        const inspector = document.getElementById('rf-inspector-tabs');
        click_studio_runtime_tab(inspector, shortcut.inspector);
        window.setTimeout(() => {
          if (shortcut.label === 'Character') {
            const characterRoot = document.getElementById('rf-model-tab');
            const characterTab = characterRoot && Array.from(
              characterRoot.querySelectorAll('[role="tablist"] button')
            ).find((candidate) => (candidate.textContent || '').trim() === 'Character');
            if (characterTab) characterTab.click();
          } else {
            const inpaint = document.querySelector('#rf-inpaint-toggle input[type="checkbox"]');
            if (inpaint && !inpaint.checked) inpaint.click();
            const inpaintPanel = document.getElementById('rf-inpaint-toggle');
            if (inpaintPanel) inpaintPanel.scrollIntoView({block: 'center'});
          }
          decorate_studio_navigation();
        }, 80);
      }, 80);
    });
    menu.insertBefore(button, chatButton || null);
  }
}

function decorate_studio_navigation(){
  const groups = document.querySelectorAll('[role="tablist"], .tab-nav');
  for (const group of groups) {
    const wrapper = group.closest('.tab-wrapper');
    if (!wrapper) continue;
    const measurement = wrapper.querySelector('.tab-container.visually-hidden, .rf-tab-menu');
    const source = measurement || group;
    const labels = Array.from(source.querySelectorAll('button'))
      .map((button) => (button.textContent || '').trim().toLowerCase());

    if (['create', 'browse', 'chat', 'settings'].every((label) => labels.includes(label))) {
      group.removeAttribute('id');
      wrapper.id = 'rf-primary-nav';
      wrapper.setAttribute('aria-label', 'Primary navigation');
      if (measurement) ensure_primary_shortcuts(wrapper, measurement);
    }

    if (['compose', 'model', 'style', 'advanced'].every((label) => labels.includes(label))) {
      group.removeAttribute('id');
      wrapper.id = 'rf-inspector-tabs';
      wrapper.setAttribute('aria-label', 'Generation controls');
    }

    if (wrapper.id === 'rf-primary-nav' || wrapper.id === 'rf-inspector-tabs') {
      group.classList.add('rf-tab-runtime');
      if (measurement) {
        measurement.classList.remove('visually-hidden');
        measurement.classList.add('rf-tab-menu');
        measurement.setAttribute('aria-hidden', 'false');

        let selected = (group.querySelector('button.selected, button[aria-selected="true"]')?.textContent || '')
          .trim().toLowerCase();
        if (wrapper.id === 'rf-primary-nav' && window.rfPrimaryMode) {
          selected = window.rfPrimaryMode;
        }
        for (const button of measurement.querySelectorAll('button')) {
          const active = (button.textContent || '').trim().toLowerCase() === selected;
          button.classList.toggle('selected', active);
          button.setAttribute('aria-selected', active ? 'true' : 'false');
          if (!button.dataset.rfBridge) {
            button.dataset.rfBridge = 'true';
            button.addEventListener('click', () => {
              const label = (button.textContent || '').trim();
              if (wrapper.id === 'rf-primary-nav') {
                window.rfPrimaryMode = label.toLowerCase();
                if (label !== 'Inpaint') {
                  const currentInpaint = document.querySelector('#rf-inpaint-toggle input[type="checkbox"]');
                  if (currentInpaint && currentInpaint.checked) currentInpaint.click();
                }
              }
              const target = Array.from(wrapper.querySelectorAll('button')).find((candidate) =>
                candidate !== button &&
                !measurement.contains(candidate) &&
                (candidate.textContent || '').trim() === label
              );
              if (target) target.click();
              if (wrapper.id === 'rf-primary-nav' && label === 'Create') {
                window.setTimeout(() => {
                  click_studio_runtime_tab(
                    document.getElementById('rf-inspector-tabs'),
                    'Compose'
                  );
                  decorate_studio_navigation();
                }, 80);
              }
            });
          }
        }
      }
    }
  }

  const promptInput = document.getElementById('rf-prompt-input');
  const canvasColumn = document.getElementById('rf-canvas-column');
  if (promptInput && canvasColumn) {
    let cursor = promptInput.parentElement;
    let composer = null;
    while (cursor && cursor !== canvasColumn) {
      if (cursor.classList.contains('gr-group')) composer = cursor;
      cursor = cursor.parentElement;
    }
    if (composer) composer.id = 'rf-composer';
  }
}

decorate_studio_navigation();
const studio_navigation_observer = new MutationObserver(decorate_studio_navigation);
studio_navigation_observer.observe(document.documentElement, {childList: true, subtree: true});
"""

from shared import state


def make_progress_html(number, text):
    if number == -1:
        number = state["last_progress"]
    else:
        state["last_progress"] = number
    return progress_html.replace("*number*", str(number)).replace("*text*", text)
