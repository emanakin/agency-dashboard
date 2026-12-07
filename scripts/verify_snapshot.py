"""Verify the published CSV snapshot and optional workbook without changing research data."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workbook',type=Path)
    args=parser.parse_args()
    manifest=json.loads((ROOT/'exports/LATEST.json').read_text())
    folder=(ROOT/manifest['directory']).resolve()
    assert folder.is_relative_to(ROOT/'exports/snapshots')
    checked={}
    for entry in manifest['files']:
        target=folder/entry['path']
        assert hashlib.sha256(target.read_bytes()).hexdigest()==entry['sha256'],target
        with target.open(encoding='utf-8-sig',newline='') as stream:
            count=sum(1 for _ in csv.DictReader(stream))
        assert count==entry['rows'],target
        checked[target.name]=count
    result={'snapshot_id':manifest['snapshot_id'],'csv_hashes_and_row_counts_verified':checked}
    if args.workbook:
        workbook_manifest=json.loads((args.workbook.parent/'workbook-manifest.json').read_text())
        assert workbook_manifest['snapshot_id']==manifest['snapshot_id'],'Workbook is an older snapshot; rebuild or verify it against its saved snapshot.'
        ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
        with zipfile.ZipFile(args.workbook) as archive:
            workbook=ET.fromstring(archive.read('xl/workbook.xml'))
            names=[sheet.attrib['name'] for sheet in workbook.findall('s:sheets/s:sheet',ns)]
            assert names==['Agencies','Routes','Contacts','Queue','Evidence'],names
            error_cells=[]
            panes=[]
            for index in range(1,6):
                sheet=ET.fromstring(archive.read(f'xl/worksheets/sheet{index}.xml'))
                error_cells.extend((names[index-1],c.attrib.get('r')) for c in sheet.findall('.//s:c',ns) if c.attrib.get('t')=='e')
                pane=sheet.find('s:sheetViews/s:sheetView/s:pane',ns)
                assert pane is not None and pane.attrib.get('ySplit')=='5' and pane.attrib.get('xSplit')=='1',pane.attrib if pane is not None else names[index-1]
                panes.append(names[index-1])
            assert not error_cells,error_cells
            jobs_count=next(entry['rows'] for entry in manifest['files'] if entry['path']=='jobs.csv')
            expected=[manifest['counts'][kind] for kind in ('organizations','routes','contacts')]+[jobs_count,manifest['counts']['sources']]
            for index,count in enumerate(expected,1):
                table=ET.fromstring(archive.read(f'xl/tables/table{index}.xml'))
                ref=table.attrib['ref']
                start,end=ref.split(':')
                actual=int(''.join(filter(str.isdigit,end)))-int(''.join(filter(str.isdigit,start)))
                assert actual==count,(ref,actual,count)
            result['workbook']={'file':str(args.workbook),'sheets':names,'error_cells':error_cells,'frozen_headers_and_first_column':panes,'table_rows':expected}
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
