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
    drawCore();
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

  let core=null,revision="",commandBusy=false;
  const messages={
    invalid_fields:"Проверьте адрес, порты, имена и формат слотов.",
    invalid_local_path:"Нужен абсолютный локальный путь.",
    core_config_rejected:"Ядро отклонило конфигурацию. Проверьте ID, адреса, порты, права и уникальность слотов.",
    invalid_tls:"Не прошла проверка TLS. Проверьте срок, IP в SAN и соответствие ключа.",
    certificate_creation_failed:"Windows не выпустила сертификат. Проверьте доступность PowerShell и CNG.",
    private_acl:"Не подтверждены права на закрытый профиль. Проверьте владельца и ACL.",
    address_or_port_busy:"Адрес недоступен или порт HTTPS занят. Проверьте IP и порт.",
    colibri_version_mismatch:"Текущий адаптер ожидает Colibri 2.1.0.",
    colibri_layout_missing:"Не найдены обязательные файлы Colibri.",
    colibri_probe_failed:"Команда версии или справки Colibri завершилась с ошибкой.",
    colibri_timeout:"Colibri не ответил за время проверки.",
    models_unavailable:"Каталог моделей недоступен.",
    profile_changed:"Настройки или экземпляр изменились. Обновите состояние и загрузите сохранённые настройки.",
    client_exists:"Такой ID Client уже выдан. Укажите новый ID.",
    startup_failed:"Ядро не запустилось. Проверьте сеть, TLS и закрытый журнал core.log.",
    drain_pending:"Ядро завершает запросы. Проверьте состояние позже. Автоматического повтора не будет.",
    identity_mismatch:"Принадлежность процесса не подтверждена.",
    listener_mismatch:"Владелец порта не совпадает с процессом ядра.",
    profile_initialization:"Не удалось открыть профиль. Проверьте путь и права записи.",
    linked_path:"Путь профиля содержит ссылку или точку перенаправления.",
    wrong_file_type:"Проверьте тип файла или каталога профиля.",
    worker_unavailable:"Нет ответа комплектного Python. Проверьте комплект и профиль, затем обновите состояние.",
    action_busy:"Другая операция ещё выполняется."
  };
  const errorText=key=>String(key).startsWith("private_acl")?"Защита профиля не подтверждена ("+key+"). Проверьте владельца и разрешения NTFS. Существующие права сохранены.":messages[key]||"Операция не подтверждена. Код "+key+".";
  function feedback(id,text,error=false){
    $(id).textContent=text;$(id).dataset.error=String(error);
  }
  function drawCore(){
    const busy=preview||commandBusy||setupBusy, running=core?.state==="running";
    const labels={running:"Ядро работает",stopped:"Ядро остановлено",draining:"Завершение запросов"};
    let text=core?.error?errorText(core.error):labels[core?.state]||"Состояние ядра не подтверждено";
    if(core?.configured===false)text="Ядро не настроено";
    if(core?.pid)text+=" · PID "+core.pid;
    if(core?.endpoint)text+=" · "+core.endpoint;
    if(core?.pending)text+=" · изменения ждут перезапуска";
    if(core?.transportError)text+=" · снимок недоступен ("+core.transportError+")";
    for(const id of ["core-state","settings-core"])$(id).textContent=preview?"Пример · управление отключено":text;
    $("side-core").textContent=preview?"Пример":running?"Процесс подтверждён":"См. состояние в обзоре";
    $("core-start").disabled=busy||!core?.configured||core.state!=="stopped";
    for(const op of ["stop","restart"])$("core-"+op).disabled=busy||!running;
    $("core-refresh").disabled=busy||!core;
    $("core-settings").hidden=!core||preview;
    for(const el of $("core-settings").querySelectorAll("input,textarea,select,button"))el.disabled=busy;
    $("preview-toggle").disabled=commandBusy;
    $("setup-banner").hidden=preview||!!core?.configured||!["unconfigured","draft","error"].includes(setupState);
    if(core?.configured)$("save-setup").disabled=true;
    const pem=$("tls_mode").value==="pem";
    $("tls-files").hidden=!pem;$("renew-line").hidden=pem;
  }
  function form(){
    const value=id=>$(id).value.trim();
    const fields=Object.fromEntries(setupKeys.map(k=>[k,value("setup-"+k)]));
    for(const key of ["bind_host","tls_mode","cert_file","key_file","client_id","client_digest","doctor_model","doctor_engine"])fields[key]=value(key);
    fields.listen_port=Number(value("listen_port"));fields.renew=$("renew").checked;
    fields.allowed_client_ips=value("allowed_client_ips").split(",").map(x=>x.trim()).filter(Boolean);
    fields.slots=value("slots").split(/\r?\n/).filter(x=>x.trim()).map(line=>{
      const match=/^(\S+)\s+(\d+)(?:\s+(\*))?$/.exec(line.trim());
      if(!match)throw Error("invalid_fields");
      return {slot_id:match[1],api_port:Number(match[2]),protected:!!match[3]};
    });
    return fields;
  }
  function fill(data){
    revision=data.revision;
    const f=data.fields;
    if(!f)return;
    for(const k of setupKeys)$("setup-"+k).value=f[k];
    for(const k of ["bind_host","listen_port","tls_mode","cert_file","key_file","client_id","client_digest","doctor_model","doctor_engine"])$(k).value=f[k];
    $("renew").checked=false;
    $("allowed_client_ips").value=f.allowed_client_ips.filter(x=>x!==f.bind_host).join(", ");
    $("slots").value=f.slots.map(s=>s.slot_id+" "+s.api_port+(s.protected?" *":"")).join("\n");
    $("certificate").textContent="Сертификат текущей конфигурации для Client · "+data.certificate;
    $("setup-status").textContent=data.pending?"Открыты настройки следующего запуска.":"Открыта сохранённая конфигурация ядра.";
    for(const key of folderKeys)folderStatus(key,"unchecked");
  }
  function proofText(p){
    const m=p.models;
    const doctor=p.doctor?"\nColibri doctor · "+p.doctor.state+" · "+
      (Object.entries(p.doctor.checks).map(([k,v])=>k+" "+v).join(", ")||"Проверьте оба пути и доступность диагностики. "+(p.doctor.reason||"")):"";
    return p.version+" · версия и справка serve проверены. Вычисления не запускались.\n"+
      "Папок моделей с признаками файлов "+m.with_metadata_markers+" из "+m.directories+
      (m.complete?"":" · просмотр неполный")+". Совместимость весов не проверена.\n"+
      (p.port==="owned"?"Порт принадлежит ядру.":"Адрес и порт доступны.")+
      (p.tls?" TLS проверен. Срок до "+p.tls.expires+". SHA-256 "+p.tls.fingerprint:" Сертификат будет создан и проверен при сохранении.")+doctor;
  }
  async function command(op,initial=false){
    if(commandBusy||preview)return;
    const edit=op==="check"||op==="save",dest=edit||op==="reload"?"setup-proof":"core-feedback";
    commandBusy=true;setupBusy=true;renderSetup();
    if(!initial)feedback(dest,"Выполняется проверка…");
    stopObservation();drawObservation();
    try{
      const read=["read","reload","refresh"].includes(op);
      const req=read?{op:"read"}:{op,revision,instance:core?.instance||""};
      if(edit)req.fields=form();
      const result=await window.managerCore.command(req);
      if(result.unbound)return;
      if(result.error)throw Error(result.error);
      core=result;
      if(op==="read"||op==="reload"||op==="save")fill(result);
      if(!read&&!edit){
        revision=result.revision;
        $("certificate").textContent="Сертификат текущей конфигурации для Client · "+result.certificate;
      }
      const state={start:"Запуск подтверждён.",stop:"Ядро остановлено.",restart:"Новый процесс подтверждён.",
        reload:"Настройки загружены.",refresh:"Состояние обновлено.",check:"Проверка без сохранения.",
        save:result.pending?"Сохранено для следующего запуска.":"Настройки сохранены."};
      feedback(dest,(state[op]||"")+(result.proof?"\n"+proofText(result.proof):""));
      if(result.proof?.doctor&&result.proof.doctor.state!=="ok")$(dest).dataset.error="true";
    }catch(error){
      core={error:error.message};feedback(dest,errorText(error.message),true);
    }finally{
      commandBusy=false;setupBusy=false;renderSetup();
      if(core&&!preview&&!observing)toggleObservation();
    }
  }
  for(const op of ["check","save","reload","refresh","start","stop","restart"])
    $("core-"+op).addEventListener("click",()=>command(op));
  $("tls_mode").addEventListener("change",drawCore);
  $("setup-card").addEventListener("input",()=>feedback("setup-proof","Изменения ещё не проверены."));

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
    if(!preview&&observation?.manager?.models){
      const models=observation.manager.models;
      $("model-count").textContent=String(models.length);
      $("model-empty").hidden=models.length>0;
      $("model-empty").textContent="Manager не сообщил о папках моделей.";
      for(const row of models){
        const item=document.createElement("div");item.className="inventory";
        item.textContent=row.name+" · "+(row.metadata?"найдены признаки модели, совместимость не проверена":"папка без признаков модели");
        list.append(item);
      }
    }else $("model-empty").textContent="Каталог пока не подключён.";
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
    if(observation?.core)core=observation.core;
    drawCore();drawModels();
    const local=observation?.local, manager=observation?.manager;
    const unified=manager?.telemetry;
    const cpu=unified?unified.cpu:local?.cpu, ram=manager?.ram||local?.ram;
    const cards=unified?.devices;
    const complete=cards?.length&&cards.every(d=>num(d.total)&&num(d.used));
    const gpu=unified?(complete?{scope:"devices",devices:cards,total:cards.reduce((s,d)=>s+d.total,0)/2**30,
      used:cards.reduce((s,d)=>s+d.used,0)/2**30}:null):manager?.gpu, slots=manager?.slots;
    const metric=(id,label,note,percentage)=>{
      $("metric-"+id).textContent=label;
      $("metric-"+id+"-note").textContent=note;
      const bar=$("bar-"+id);
      bar.dataset.fill="";
      // CSS buckets avoid inline style under strict CSP; rounded 5% visual only.
      if(num(percentage))bar.dataset.fill=String(Math.round(Math.min(100,Math.max(0,percentage))/5)*5);
    };
    metric("cpu",num(cpu?.utilization)?fmt(cpu.utilization)+"%":"—",
      cpu?(cpu.physical?cpu.physical+" ядер · ":"")+cpu.logical+" потоков · "+(unified?"Manager":"локальная ОС")+(cpu.model?" · "+cpu.model:""):"Не измерено",cpu?.utilization);
    metric("ram",ram?fmt(ram.total-ram.free)+" / "+fmt(ram.total)+" GiB":"—",
      ram?(manager?.ram?"Manager":"Локальная ОС")+" · доступно "+fmt(ram.free)+" GiB":"Не измерено",ram?100*(ram.total-ram.free)/ram.total:null);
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
    const measure=(v,unit,scale=1)=>num(v)?fmt(v/scale)+" "+unit:"—";
    const gib=v=>measure(v,"GiB",2**30);
    renderRows("observed-gpus",cards?cards.map(d=>[d.name,d.id,"VRAM "+gib(d.used)+" / "+gib(d.total),
      "свободно "+gib(d.free),"WDDM dedicated "+gib(d.dedicated),"shared "+gib(d.shared),measure(d.load,"%"),measure(d.temp,"°C")].join(" · ")):gpu?.devices?gpu.devices.map(d=>d.name+" · "+fmt(d.used)+" / "+fmt(d.total)+" GiB"):[gpu?"GPU 0 · "+fmt(gpu.used)+" / "+fmt(gpu.total)+" GiB":"Нет подтверждённых данных"]);
    $("engine-summary").textContent=unified?"GPU: "+(unified.gpuState||"unavailable")+" · Адаптер Colibri · CLI при настройке: "+(unified.cli||"—"):"";
    renderRows("observed-performance",(unified?.details||[]).map(d=>[
      d.slot,d.instance,({stopped:"Остановлен",starting:"Загрузка",ready:"Готов",generating:"Генерация",busy:"Занят",stopping:"Остановка",error:"Ошибка",unknown:"Неизвестно"})[d.state],
      d.model||(d.selection==="empty"?"Модель не выбрана":"—"),d.mode||"Режим —",d.caps.join(", "),d.error,
      ...d.nodes.map(n=>"GPU "+n.id+" / "+n.node+" · dedicated "+measure(n.used,"GiB")+" · shared "+measure(n.shared,"GiB")),
      "working set "+measure(d.memory.working_set,"GiB"),"private commit "+measure(d.memory.private_commit,"GiB"),
      "VRAM "+measure(d.memory.dedicated_gpu,"GiB"),"shared "+measure(d.memory.shared_gpu,"GiB"),
      "текущая "+measure(d.request.current_tok_s,"т/с"),"средняя за запрос "+measure(d.request.request_mean_tok_s,"т/с"),
      "первый токен "+measure(d.request.first_token_s,"с"),"вход / выход "+(d.request.prompt_tokens??"—")+" / "+(d.request.output_tokens??"—")
    ].filter(x=>x!=null).join(" · ")));
    renderRows("observed-slots",Array.isArray(slots)?(slots.length?slots.map(s=>[
      s.slot,s.port?"порт "+s.port:null,s.protected?"защищён":null,s.state,s.model,s.mode,
      s.context?s.context+" ток.":null,s.reported?.length?"API сообщает "+s.reported.join(", "):null,
      s.scheduler?"активно "+s.scheduler.active+", в очереди "+s.scheduler.queued+", ёмкость "+s.scheduler.capacity:null
    ].filter(Boolean).join(" · ")):["Нет разрешённых слотов"]):["Нет подтверждённых данных"]);
    renderRows("observed-catalog",manager?.catalog?.length?manager.catalog.map(m=>[
      m.name,m.files===true?"файлы найдены":m.files===false?"файлы не найдены":"файлы не проверены",
      m.checked===true?"среда проверена":"среда не подтверждена","готовых экземпляров "+(m.running??"—")
    ].join(" · ")):["Нет подтверждённого каталога"]);
    const stopped=core?.state==="stopped";
    status($("manager-status"),manager?"ONLINE":stopped?"ОСТАНОВЛЕНО":"НЕИЗВЕСТНО",manager?"ready":"");
    $("manager-name").textContent=manager?.name||"Локальный Manager";
    $("manager-detail").textContent=manager?(unified?.partial?"Только оборудование · ":"Получен авторизованный снимок · ")+new Date(manager.stamp).toLocaleTimeString():
      stopped?"В этом профиле ядро остановлено.":"Нет свежего авторизованного снимка.";
    status($("shell-status"),observation?"НАБЛЮДЕНИЕ":"НЕ ПРОВЕРЕНО");
    $("observation-source").textContent=observing?(observation?(manager?"Данные Manager получены.":"Manager не подключён."):"Ожидаем измерение…"):"Измерения отключены. Источник Manager не подключён.";
  }
  async function poll(epoch){
    if(!observing||preview||epoch!==observationEpoch)return;
    try{
      const data=await window.managerObservation.read();
      if(epoch!==observationEpoch||!observing||preview)return;
      observation=data;
    }catch(_){
      if(epoch!==observationEpoch||!observing||preview)return;
      if(core)core={error:"worker_unavailable"};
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
    $("core-feedback").hidden=value;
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
  loadSetup().then(()=>command("read",true));
})();
