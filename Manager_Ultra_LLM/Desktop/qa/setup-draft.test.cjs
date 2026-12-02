"use strict";
const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const os=require("node:os");
const path=require("node:path");
const {validateDraft,createDraftStore}=require("../setup-draft.cjs");
const example={manager_id:"test-manager",display_name:"Тестовый Manager",
  colibri_root:"C:\\synthetic\\Colibri",models_root:"D:\\synthetic\\models"};
function fixture(t){
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),"mgui-setup-"));
  t.after(()=>fs.rmSync(dir,{recursive:true,force:true}));
  return {dir,store:createDraftStore(dir),file:path.join(dir,"mgui-setup-v1","draft.json")};
}
test("clean profile reads unconfigured without creating files",t=>{
  const {dir,store}=fixture(t);
  assert.deepEqual(store.read(),{state:"unconfigured",draft:null});
  assert.deepEqual(fs.readdirSync(dir),[]);
});
test("missing profile directory stays absent until explicit save",t=>{
  const {dir}=fixture(t);
  const target=path.join(dir,"new-profile");
  const store=createDraftStore(target);
  assert.deepEqual(store.read(),{state:"unconfigured",draft:null});
  assert.equal(fs.existsSync(target),false);
  assert.deepEqual(store.save(example),{state:"draft",draft:example});
});
test("explicit save, readback after store recreation, then edit",t=>{
  const {dir,store,file}=fixture(t);
  assert.deepEqual(store.save(example),{state:"draft",draft:example});
  assert.deepEqual(createDraftStore(dir).read(),{state:"draft",draft:example});
  const edited={...example,display_name:"Обновлённый"};
  assert.deepEqual(store.save(edited),{state:"draft",draft:edited});
  assert.deepEqual(fs.readdirSync(path.dirname(file)),["draft.json"]);
});
test("invalid draft does not create profile file",t=>{
  const {dir,store}=fixture(t);
  assert.throws(()=>store.save({...example,manager_id:"bad id"}),/invalid_manager_id/);
  assert.deepEqual(fs.readdirSync(dir),[]);
});
test("reject missing, extra and secret or control fields",()=>{
  for(const field of ["manager_id","display_name","colibri_root","models_root"]){
    const bad={...example};delete bad[field];
    assert.throws(()=>validateDraft(bad),/invalid_fields/);
  }
  for(const [field,value] of [["token","secret"],["control",{owner_go:true}],["profile_path","C:\\other"]])
    assert.throws(()=>validateDraft({...example,[field]:value}),/invalid_fields/);
});
test("identity/name match core bounds; no hidden defaults",()=>{
  for(const id of ["","-bad","x".repeat(65),"имя","abc\n"])assert.throws(()=>validateDraft({...example,manager_id:id}),/invalid_manager_id/);
  for(const name of [""," ","x".repeat(81),"abc\n"])assert.throws(()=>validateDraft({...example,display_name:name}),/invalid_display_name/);
  assert.equal(validateDraft({...example,display_name:"  Имя  "}).display_name,"Имя");
});
test("reject relative, UNC, traversal, device paths and invalid characters",()=>{
  for(const field of ["colibri_root","models_root"]){
    for(const value of ["","C:relative","relative","\\\\server\\share","\\\\?\\C:\\path","C:\\a\\..\\b","C:\\a\\.","C:\\a?b","C:\\a ","C:\\a\nb"])
      assert.throws(()=>validateDraft({...example,[field]:value}),new RegExp("invalid_"+field));
  }
  assert.equal(validateDraft({...example,colibri_root:"C:\\Нейрополис\\Colibri 2"}).colibri_root,"C:\\Нейрополис\\Colibri 2");
});
test("invalid edit preserves previous file",t=>{
  const {store,file}=fixture(t);store.save(example);const bytes=fs.readFileSync(file);
  assert.throws(()=>store.save({...example,models_root:"relative"}),/invalid_models_root/);
  assert.deepEqual(fs.readFileSync(file),bytes);
});
test("corrupt and unknown schema fail closed and remain unchanged",t=>{
  const {store,file}=fixture(t);store.save(example);
  for(const raw of ["{",JSON.stringify({schema_version:2,draft:example}),JSON.stringify({schema_version:1,draft:{...example,token:"secret"}})]){
    fs.writeFileSync(file,raw);
    assert.throws(()=>store.read());assert.throws(()=>store.save(example));
    assert.equal(fs.readFileSync(file,"utf8"),raw);
  }
});
test("separate profiles never share drafts",t=>{
  const {dir,store}=fixture(t);store.save(example);
  const other=path.join(dir,"other");fs.mkdirSync(other);
  assert.deepEqual(createDraftStore(other).read(),{state:"unconfigured",draft:null});
});
test("hard-linked draft is refused",t=>{
  const {store,file,dir}=fixture(t);store.save(example);
  const other=path.join(dir,"hardlink");
  fs.linkSync(file,other);
  const original=fs.readFileSync(other);
  assert.throws(()=>store.read(),/unsafe_draft/);
  assert.throws(()=>store.save(example),/unsafe_draft/);
  assert.deepEqual(fs.readFileSync(other),original);
});
