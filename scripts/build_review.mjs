// Optional presentation export. Run with the Codex bundled Node/artifact-tool runtime.
import fs from 'node:fs/promises';
import path from 'node:path';
import { Workbook, SpreadsheetFile } from '@oai/artifact-tool';

const root=path.resolve(process.argv[2] || '.');
const output=path.resolve(process.argv[3] || path.join(root,'outputs','current','agency-review.xlsx'));
const manifest=JSON.parse(await fs.readFile(path.join(root,'exports','LATEST.json'),'utf8'));
const records=JSON.parse(await fs.readFile(path.join(root,manifest.directory,'records.json'),'utf8'));
const status=JSON.parse(await fs.readFile(path.join(root,manifest.directory,'status.json'),'utf8'));
const workbook=Workbook.create();
const names=Object.fromEntries(records.organizations.map(r=>[r.id,r.name]));
const join=value=>Array.isArray(value)?value.join(', '):(value??'');
const literal=value=>typeof value==='string' && /^[=+\-@]/.test(value.trimStart()) ? "'"+value : value;
const dataSet=(name,title,headers,data,widths)=>{
  const sheet=workbook.worksheets.add(name);
  sheet.showGridLines=false;
  sheet.getRangeByIndexes(0,0,data.length+6,headers.length).format.font={name:'Arial',size:10,color:'#172435'};
  sheet.getRange('A2').values=[[title]];
  sheet.getRange('A2').format.font={name:'Arial',size:14,bold:true,color:'#172435'};
  sheet.getRange('A3').values=[['Checked 2026-12-06. Snapshot '+manifest.snapshot_id+'. Research only; no submissions sent.']];
  sheet.getRange('A3').format.font={name:'Arial',size:10,italic:true,color:'#536174'};
  const tableData=[headers,...data.map(row=>row.map(literal))];
  sheet.getRangeByIndexes(4,0,tableData.length,headers.length).values=tableData;
  const range=sheet.getRangeByIndexes(4,0,tableData.length,headers.length);
  const table=sheet.tables.add('A5:'+String.fromCharCode(64+headers.length)+(5+data.length),true,name.replaceAll(' ','')+'Table');
  table.showFilterButton=true;
  const header=sheet.getRangeByIndexes(4,0,1,headers.length);
  header.format.fill='#263C55';
  header.format.font={name:'Arial',size:10,bold:true,color:'#FFFFFF'};
  header.format.rowHeight=30;
  header.format.horizontalAlignment='center';
  header.format.verticalAlignment='center';
  header.format.wrapText=true;
  if(data.length){
    const body=sheet.getRangeByIndexes(5,0,data.length,headers.length);
    body.format.rowHeight=name==='Queue'?64:(name==='Routes'?48:(name==='Agencies'?36:30));
    body.format.wrapText=true;
    body.format.verticalAlignment='top';
  }
  widths.forEach((width,index)=>{sheet.getRangeByIndexes(4,index,tableData.length,1).format.columnWidth=width;});
  sheet.freezePanes.freezeRows(5);
  sheet.freezePanes.freezeColumns(1);
  return sheet;
};

const organizations=records.organizations.map(org=>{
  const route=records.routes.find(r=>r.organization_id===org.id);
  return [org.name,join(org.categories),org.verification_status,route?.status||'unknown',route?.channel||'unknown',route?.email||route?.url||'',org.verification_status==='needs_review' || route?.status==='unknown' ? (route?.notes||org.notes):'',join(org.source_ids)];
});
const agencySheet=dataSet('Agencies','Toronto and GTA agency research',
 ['Agency','Focus','Verification','Submission status','Channel','Application destination','Needs review','Evidence IDs'],organizations,[32,27,23,19,13,57,72,52]);
agencySheet.tabColor='#263C55';
agencySheet.getRange('C6:D20').conditionalFormats.add('containsText',{text:'needs_review',format:{fill:'#FFF0CF',font:{color:'#7A4600'}}});
agencySheet.getRange('D6:D20').conditionalFormats.add('containsText',{text:'unknown',format:{fill:'#FFF0CF',font:{color:'#7A4600'}}});

dataSet('Routes','Published application routes',
 ['Agency','Category','Channel','Status','Email','Page or form','Requirements','Restrictions','Follow-up policy','Evidence IDs'],
 records.routes.map(r=>[names[r.organization_id],r.category,r.channel,r.status,r.email,r.url,r.requirements,r.restrictions,r.follow_up_policy,join(r.source_ids)]),[31,17,12,16,39,58,82,78,65,50]);

dataSet('Contacts','Public professional contacts',
 ['Agency','Name','Role','Email','Purpose','Verification','Notes','Evidence IDs'],
 records.contacts.map(r=>[names[r.organization_id],r.name,r.role,r.email,r.purpose,r.verification_status,r.notes||'',join(r.source_ids)]),[31,26,42,44,19,23,65,50]);

dataSet('Queue','Remaining research and completed work',
 ['Task ID','Status','Priority','Area or organization','Task','Result'],
 records.jobs.map(r=>[r.id,r.status,r.priority,r.scope,r.instruction,r.result]),[37,17,10,36,90,85]);

const evidence=dataSet('Evidence','Source observations',
 ['Source ID','Title','Source type','Checked at (UTC)','Source URL','Observed facts and limitations'],
 records.sources.map(r=>[r.id,r.title,r.source_type,new Date(r.checked_at),r.url,r.summary]),[43,46,22,26,67,105]);
evidence.getRangeByIndexes(5,3,records.sources.length,1).setNumberFormat('yyyy-mm-dd hh:mm');
evidence.getRangeByIndexes(5,0,records.sources.length,6).format.rowHeight=56;

workbook.recalculate();
const inspection=await workbook.inspect({kind:'table',range:'Agencies!A5:F9',include:'values,formulas',tableMaxRows:5,tableMaxCols:6,maxChars:2500});
console.log(inspection.ndjson);
const errors=await workbook.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:30},summary:'Final formula error scan',maxChars:2000});
console.log(errors.ndjson);
await fs.mkdir(path.dirname(output),{recursive:true});
const previewDir=path.join(path.dirname(output),'previews');
await fs.mkdir(previewDir,{recursive:true});
for(const [name,range] of [['Agencies','A1:F12'],['Routes','A5:F10'],['Contacts','A5:F10'],['Queue','A5:D12'],['Evidence','A5:D10'],['Agencies','G5:H12'],['Routes','G5:I10'],['Queue','E5:F10'],['Evidence','E5:F10']]){
  const preview=await workbook.render({sheetName:name,range,scale:1.4,format:'png'});
  await fs.writeFile(path.join(previewDir,name+'-'+range.replace(':','-')+'.png'),new Uint8Array(await preview.arrayBuffer()));
}
const xlsx=await SpreadsheetFile.exportXlsx(workbook);
await xlsx.save(output);
await fs.writeFile(path.join(path.dirname(output),'workbook-manifest.json'),JSON.stringify({snapshot_id:manifest.snapshot_id,created_at:new Date().toISOString(),file:path.basename(output),counts:status.counts,sheets:5},null,2));
console.log(JSON.stringify({output,snapshot:manifest.snapshot_id,counts:status.counts}));
