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
  let observing=false, observationEpoch=0, timer=null, observation=null;
  const setupKeys=["manager_id","display_name","colibri_root","models_root"];
  let setupState="loading",setupBusy=false;
  const folderKeys=["colibri_root","models_root"];
  const folderLabels={
    unchecked:"Не проверено",
    checking:"Проверка выбранной папки…",
    folder_accessible:"Каталог доступен. Наличие и совместимость моделей не проверены.",
    colibri_layout_present:"Штатная структура Colibri найдена. Версия и запуск не проверены.",
    colibri_layout_missing:"Не найдены обязательные файлы Colibri. Проверьте корневую папку.",
    folder_unavailable:"Каталог или диалог недоступен. Выберите папку повторно.",
    linked_path:"Обнаружена символическая ссылка или junction. Выберите обычный каталог.",
    not_directory:"Выбранный путь не является каталогом.",
    invalid_path:"Допустим абсолютный путь с буквой диска, без UNC и специальных путей.",
    folder_busy:"Диалог уже открыт."
  };
  function folderStatus(kind,state){
    const el=$("check-"+kind);
    el.dataset.state=Object.hasOwn(folderLabels,state)?state:"folder_unavailable";
    el.textContent=folderLabels[el.dataset.state];
  }
  async function pickSetupFolder(kind){
    if(preview||setupBusy||!["unconfigured","draft"].includes(setupState))return;
    const previous=$("check-"+kind).dataset.state;
    setupBusy=true;renderSetup();folderStatus(kind,"checking");
    try{
      const result=await window.managerSetup.pickFolder(kind);
      if(preview){folderStatus(kind,previous);return;}
      if(result.state==="cancelled"){folderStatus(kind,previous);return;}
      if(result.state==="selected"){
        $("setup-"+kind).value=result.path;
        folderStatus(kind,result.check);
      }else folderStatus(kind,result.reason||"folder_unavailable");
    }catch(_){folderStatus(kind,"folder_unavailable");}
    finally{setupBusy=false;renderSetup();}
  }
  const setupErrors={invalid_fields:"Проверьте все поля.",invalid_manager_id:"Идентификатор: 1–64 символа, латиница, цифры, точка, дефис или подчёркивание; первый символ — буква или цифра.",invalid_display_name:"Укажите имя длиной 1–80 символов.",invalid_colibri_root:"Укажите абсолютный локальный путь к Colibri.",invalid_models_root:"Укажите абсолютный локальный путь к моделям.",save_failed:"Черновик не сохранён. Проверьте доступность отдельного профиля."};
  function renderSetup(){
    const available=["unconfigured","draft"].includes(setupState);
    $("setup-banner").hidden=preview||!["unconfigured","draft","error"].includes(setupState);
    $("setup-banner-text").textContent=setupState==="draft"?"Черновик сохранён. Ядро не настроено.":setupState==="error"?"Черновик недоступен. Ядро не настроено.":"Manager не настроен.";
    $("save-setup").disabled=preview||setupBusy||!available;
    for(const key of setupKeys)$("setup-"+key).disabled=preview||setupBusy||!available;
    for(const key of folderKeys)$("pick-"+key).disabled=preview||setupBusy||!available;
  }
  async function loadSetup(){
    try{
      const result=await window.managerSetup.read();
      setupState=result.state;
      if(setupState==="draft")for(const key of setupKeys)$("setup-"+key).value=result.draft[key];
      $("setup-status").textContent=setupState==="draft"?"Черновик восстановлен. Подключение не выполнено.":setupState==="unconfigured"?"Профиль пуст. Заполните поля.":"Отдельный профиль недоступен; сохранение заблокировано.";
    }catch(_){setupState="error";$("setup-status").textContent="Не удалось прочитать черновик. Сохранение заблокировано.";}
    for(const key of folderKeys)folderStatus(key,"unchecked");
    renderSetup();
  }
  async function saveSetup(){
    if(preview||setupBusy||!["unconfigured","draft"].includes(setupState))return;
    const draft=Object.fromEntries(setupKeys.map(key=>[key,$("setup-"+key).value]));
    setupBusy=true;renderSetup();
    try{
      const result=await window.managerSetup.save(draft);
      if(result.state==="draft"){
        setupState="draft";
        for(const key of setupKeys)$("setup-"+key).value=result.draft[key];
        $("setup-status").textContent="Черновик сохранён. Версия, совместимость и подключение ядра не подтверждены.";
      }else{
        $("setup-status").textContent=setupErrors[result.reason]||setupErrors.save_failed;
        if(!result.reason||result.reason==="save_failed")setupState="error";
      }
    }catch(_){setupState="error";$("setup-status").textContent=setupErrors.save_failed;}
    finally{setupBusy=false;renderSetup();}
  }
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
  const num=n=>typeof n==="number"&&Number.isFinite(n);
  const fmt=n=>num(n)?n.toFixed(1).replace(/\.0$/,""):"—";
  function drawObservation(){
    if(preview)return;
    const local=observation?.local, manager=observation?.manager;
    const cpu=local?.cpu, ram=local?.ram, gpu=manager?.gpu, slots=manager?.slots;
    const metric=(id,label,note,percentage)=>{
      $("metric-"+id).textContent=label;
      $("metric-"+id+"-note").textContent=note;
      const bar=$("bar-"+id);
      bar.dataset.fill="";
      // CSS buckets avoid inline style under strict CSP; rounded 5% visual only.
      if(num(percentage))bar.dataset.fill=String(Math.round(Math.min(100,Math.max(0,percentage))/5)*5);
    };
    metric("cpu",num(cpu?.utilization)?fmt(cpu.utilization)+"%":"—",
      cpu?cpu.logical+" логич. CPU · локальная ОС"+(cpu.model?" · "+cpu.model:""):"Не измерено",cpu?.utilization);
    metric("ram",ram?fmt(ram.total-ram.free)+" / "+fmt(ram.total)+" GiB":"—",
      ram?"Локальная ОС · доступно "+fmt(ram.free)+" GiB":"Не измерено",ram?100*(ram.total-ram.free)/ram.total:null);
    metric("vram",gpu?fmt(gpu.used)+" / "+fmt(gpu.total)+" GiB":"—",
      gpu?(gpu.scope==="gpu0"?"Только GPU 0":"GPU: "+gpu.devices.length+" · сумма физических объёмов"):"Нет подтверждённых данных Manager",
      gpu?100*gpu.used/gpu.total:null);
    const ready=Array.isArray(slots)?slots.filter(s=>["READY","BUSY"].includes(s.state)).length:null;
    const known=Array.isArray(slots)&&slots.every(s=>s.state!=="UNKNOWN");
    metric("models",known&&slots.length?ready+" / "+slots.length:"—",known?(slots.length?"READY/BUSY · разрешённые слоты":"Нет разрешённых слотов"):"Нет подтверждённого каталога",known&&slots.length?100*ready/slots.length:null);
    const renderRows=(id,lines)=>{
      const parent=$(id);parent.replaceChildren();
      for(const line of lines){const li=document.createElement("li");li.textContent=line;parent.append(li);}
    };
    $("observation-details").hidden=!manager;
    $("manager-ram").textContent=manager?.ram?"RAM Manager: "+fmt(manager.ram.total-manager.ram.free)+" / "+fmt(manager.ram.total)+" GiB":"RAM Manager: —";
    renderRows("observed-gpus",gpu?.devices?gpu.devices.map(d=>d.name+" · "+fmt(d.used)+" / "+fmt(d.total)+" GiB"):[gpu?"GPU 0 · "+fmt(gpu.used)+" / "+fmt(gpu.total)+" GiB":"Нет подтверждённых данных"]);
    renderRows("observed-slots",Array.isArray(slots)?(slots.length?slots.map(s=>s.slot+" · "+(s.model||"—")+" · "+(s.mode||"—")+" · "+s.state+(s.context?" · "+s.context+" ток.":"")):["Нет разрешённых слотов"]):["Нет подтверждённых данных"]);
    status($("manager-status"),manager?"ONLINE":"НЕИЗВЕСТНО",manager?"ready":"");
    $("manager-name").textContent=manager?.name||"Локальный Manager";
    $("manager-detail").textContent=manager?"Получен авторизованный snapshot · "+new Date(manager.stamp).toLocaleTimeString():"Ядро не подключено; состояние не подтверждено.";
    status($("shell-status"),observation?"НАБЛЮДЕНИЕ":"НЕ ПРОВЕРЕНО");
    $("observation-source").textContent=observing?(observation?"Локальные ресурсы ОС · "+(manager?"snapshot Manager получен.":"Manager не подключён."):"Ожидаем измерение…"):"Измерения отключены. Источник Manager не подключён.";
  }
  async function poll(epoch){
    if(!observing||preview||epoch!==observationEpoch)return;
    try{
      const data=await window.managerObservation.read();
      if(epoch!==observationEpoch||!observing||preview)return;
      observation=data;
    }catch(_){
      if(epoch!==observationEpoch||!observing||preview)return;
      observation=null;
    }
    drawObservation();
    timer=setTimeout(()=>poll(epoch),3000);
  }
  function stopObservation(){
    observing=false;observationEpoch++;clearTimeout(timer);timer=null;observation=null;
    $("observe-toggle").setAttribute("aria-pressed","false");
    $("observe-toggle").textContent="Ресурсы: обновлять";
  }
  function toggleObservation(){
    if(preview)return;
    if(observing){stopObservation();drawObservation();return;}
    observing=true;observationEpoch++;
    $("observe-toggle").setAttribute("aria-pressed","true");
    $("observe-toggle").textContent="Ресурсы: остановить";
    drawObservation();poll(observationEpoch);
  }
  function setPreview(value) {
    stopObservation();
    $("observe-toggle").disabled=value;
    $("observation-details").hidden=true;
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
    $("settings-mode").textContent=value?"Демонстрационные данные · OFFLINE":"Локальное наблюдение · чтение";
    drawModels();
    if(!value)drawObservation();
    renderSetup();
  }
  $("open-setup").addEventListener("click",()=>showPage("settings"));
  $("save-setup").addEventListener("click",saveSetup);
  for(const key of folderKeys){
    $("pick-"+key).addEventListener("click",()=>pickSetupFolder(key));
    $("setup-"+key).addEventListener("input",()=>folderStatus(key,"unchecked"));
  }
  $("observe-toggle").addEventListener("click",toggleObservation);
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
  loadSetup();
})();
