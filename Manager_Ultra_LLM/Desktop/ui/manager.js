"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const names = {overview:"Обзор",models:"Модели LLM",clients:"Подключения",events:"События",settings:"Настройки"};
  const examples = [
    {id:"qwen", name:"Qwen · пример", state:"READY", label:"Запущена", mode:"CUDA", slot:"slot 1",
      CPU:["32768","8","Авто","Авто","—","—","—","CPU · пример"], CUDA:["65536","8","Авто","Авто","GPU 0","Авто","1024","CUDA · пример"]},
    {id:"kat", name:"KAT-Coder · пример", state:"STOPPED", label:"Остановлена", mode:null, slot:"slot 2",
      CPU:["16384","6","Авто","Авто","—","—","—","CPU · пример"], CUDA:["32768","6","Авто","Авто","GPU 0","Авто","Авто","CUDA · пример"]},
    {id:"other", name:"LLM · пример", state:"BUSY", label:"Занята", mode:"CPU", slot:"slot 3",
      CPU:["8192","4","Авто","Авто","—","—","—","CPU · пример"], CUDA:["8192","4","Авто","Авто","GPU 0","Авто","Авто","CUDA · пример"]}
  ];
  const fields = ["context","threads","output","ram","gpu","vram","chain","preset"];
  let preview = false, selected = null, mode = null, wideCollapsed = false;
  const narrow = matchMedia('(max-width:760px)');
  function setCollapsed(value) {
    $('shell').classList.toggle('collapsed',value);
    const button=$('toggle-nav');
    button.setAttribute('aria-expanded',String(!value));
    const label=value?'Развернуть меню':'Свернуть меню';
    button.setAttribute('aria-label',label);button.title=label;
  }
  function showPage(page) {
    if (!Object.hasOwn(names,page)) return;
    for (const key of Object.keys(names)) {
      $("page-"+key).hidden = key !== page;
      const button = $("nav-"+key);
      button.classList.toggle("selected",key===page);
      if (key===page) button.setAttribute("aria-current","page");
      else button.removeAttribute("aria-current");
    }
    $("page-name").textContent=names[page];
    $("workspace").scrollTop=0;
    if(narrow.matches)setCollapsed(true);
  }
  function status(element,text,kind="") {
    element.textContent=text;
    element.className="status-pill"+(kind?" "+kind:"");
  }
  function choose(id) {
    if (!preview) return;
    const model=examples.find(row=>row.id===id);
    if (!model) return;
    selected=model;mode=model.mode || "CPU";
    drawModels();
    document.querySelector('[data-model="'+id+'"]').focus({preventScroll:true});
  }
  function drawModels() {
    const list=$("model-list");
    list.replaceChildren();
    $("model-empty").hidden=preview;
    $("model-count").textContent=preview?String(examples.length):"—";
    if (preview) {
      for (const row of examples) {
        const button=document.createElement("button");
        button.className="model-row";button.type="button";button.dataset.model=row.id;
        button.setAttribute("aria-pressed",String(selected===row));
        const title=document.createElement("strong");title.textContent=row.name;
        const meta=document.createElement("small");meta.textContent=row.slot+(row.mode?" · "+row.mode:"");
        const state=document.createElement("span");
        status(state,row.label,row.state==="READY"?"ready":row.state==="BUSY"?"busy":"");
        button.append(title,meta,state);button.addEventListener("click",()=>choose(row.id));list.append(button);
      }
    }
    $("selected-name").textContent=selected?selected.name:"Модель не выбрана";
    $("selected-meta").textContent=selected?selected.slot+" · демонстрационный экземпляр":"Фактические параметры не получены.";
    status($("selected-state"),selected?selected.label:"НЕИЗВЕСТНО",
      selected?.state==="READY"?"ready":selected?.state==="BUSY"?"busy":"");
    for (const item of ["CPU","CUDA"]) {
      const button=$("mode-"+item.toLowerCase());
      button.disabled=!selected;
      button.setAttribute("aria-pressed",String(mode===item));
    }
    fields.forEach((field,index)=>{$("field-"+field).value=selected&&mode?selected[mode][index]:"—";});
    $("profile-hint").textContent=selected?"Демонстрационный профиль. Ничего не сохраняется и не применяется.":"Параметры не подтверждены. Сохранение и применение подключаются на MGUI-05.";
  }
  function setPreview(value) {
    preview=value;selected=value?examples[0]:null;mode=selected?.mode||null;
    $("preview-banner").hidden=!value;
    $("preview-toggle").setAttribute("aria-pressed",String(value));
    $("preview-toggle").textContent=value?"Выйти из примера":"Пример интерфейса";
    status($("shell-status"),value?"ПРИМЕР · OFFLINE":"НЕ ПРОВЕРЕНО",value?"demo":"");
    status($("manager-status"),value?"ONLINE · ПРИМЕР":"НЕИЗВЕСТНО",value?"demo":"");
    $("manager-name").textContent=value?"Вычислительный узел · пример":"Локальный Manager";
    $("manager-detail").textContent=value?"Условное состояние, не данные оборудования.":"Работающий процесс ещё не проверен.";
    const metrics=[["cpu","22%","22"],["ram","22 / 64 ГБ","34"],["vram","3 / 8 ГБ","38"],["models","2 / 3","67"]];
    for (const [id,label,fill] of metrics) {
      $("metric-"+id).textContent=value?label:"—";
      $("metric-"+id+"-note").textContent=value?"Демонстрационные данные":id==="models"?"Каталог не подключён":"Не измерено";
      $("bar-"+id).dataset.fill=value?fill:"";
    }
    $("settings-mode").textContent=value?"Демонстрационные данные · OFFLINE":"OFFLINE · интерфейс";
    drawModels();
  }
  $("navigation").addEventListener("click",event=>{
    const button=event.target.closest("button[data-page]");
    if (button) showPage(button.dataset.page);
  });
  $("open-models").addEventListener("click",()=>showPage("models"));
  $("toggle-nav").addEventListener("click",()=>{
    const collapsed=!$("shell").classList.contains("collapsed");
    if(!narrow.matches)wideCollapsed=collapsed;
    setCollapsed(collapsed);
  });
  $("preview-toggle").addEventListener("click",()=>setPreview(!preview));
  for (const item of ["CPU","CUDA"]) $("mode-"+item.toLowerCase()).addEventListener("click",()=>{
    if (preview&&selected) {mode=item;drawModels();}
  });
  narrow.addEventListener('change',()=>setCollapsed(narrow.matches||wideCollapsed));
  setCollapsed(narrow.matches||wideCollapsed);
  setPreview(false);
  showPage("overview");
})();
