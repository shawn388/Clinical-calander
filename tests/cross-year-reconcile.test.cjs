const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const {execFileSync} = require('node:child_process');
const {test} = require('node:test');
const E = require('../apps_script/Engine.gs');
const hash = x => crypto.createHash('sha256').update(String(x)).digest('hex');
const python = process.env.PYTHON || 'python';
const fixtures = () => JSON.parse(execFileSync(python, ['-c', `
from datetime import date
import json, os, sys
sys.path.insert(0, os.path.join(os.getcwd(), 'tests'))
from test_cross_year import fixture, NAME, SAME_YEAR, parse_pdf
print(json.dumps([
    parse_pdf(fixture(heading=SAME_YEAR, end=date(2026,12,26)), 'fictional-202611-202612.pdf'),
    parse_pdf(fixture(), NAME),
    parse_pdf(fixture(broken_day=True, empty=True), NAME),
    parse_pdf(fixture(empty=True, heading='November, 2026 – January, 2026 (draft)')),
    parse_pdf(fixture(empty=True, heading='November, 2026', second_heading='Archive label: January')),
    parse_pdf(fixture(empty=True, second_site='Collier')),
    parse_pdf(fixture(empty=True, pages_sites=['Lee County','Collier']), NAME),
    parse_pdf(fixture(empty=True, second_heading='Report period: February, 2027 – March, 2027'), NAME),
    parse_pdf(fixture(empty=True, second_heading='Calendar date range: 2027-02-01 to 2027-03-31'), NAME),
    parse_pdf(fixture(empty=True, second_heading='Schedule: Feb 2027 – Mar 2027'), NAME),
    parse_pdf(fixture(empty=True, second_heading='Report period (MM/YYYY): 02/2027 – 03/2027'), NAME),
    parse_pdf(fixture(empty=True, second_heading='Extra label: Feb. 2027 – Mar. 2027'), NAME),
    parse_pdf(fixture(empty=True, second_heading='Extra label: 02/2027 – 03/2027'), NAME),
    parse_pdf(fixture(empty=True, second_heading='Calendar generated on 12/9/2026 at 1:00 AM'), NAME),
    parse_pdf(fixture(empty=True, second_heading='Calendar generated on 12/3/2026 at 1:00 AM'), NAME),
    parse_pdf(fixture(empty=True, second_heading=
      'Report period (Feb 2027 – Mar 2027): November, 2026 – January, 2027'), NAME),



    *[parse_pdf(fixture(empty=True,pages=[
        ('Lee County',h,date(2026,12,6),date(2026,12,19)) for h in pair]))
      for pair in [(SAME_YEAR, 'November, 2026 – January, 2027'), ('November, 2026 – January, 2027', SAME_YEAR)]]

]))
`], {encoding:'utf8'}));
test('accepted cross-year grid preserves old appointment and reminder identities; ambiguous grid cannot cancel', () => {
 const [old, next, ...ambiguous] = fixtures();
 const state = E.init({});
 const env = {hash, now:Date.parse('2026-12-05T15:00:00Z'), timezone:'America/New_York', liveEmail:false,
  owner:'owner@example.test', to:[], expectedSites:['Brewster Ambulance Service Lee County'], reviewLink:id=>'https://example.test/'+id};
 const roster = E.buildRoster(['Oak','Ash','Pine'].map((name,i)=>({student_id:'fict-'+i,first_name:'Fictional',
  last_name:name,email:name+'@example.test',status:'ACTIVE',source_tab:'Students',source_row:i+2})),state.students,env);
 function ingest(parsed, id, stamp) {
   parsed.generated_at = stamp;
   return E.ingest(state, env, {message_id:id,attachment_id:id+'-pdf',sha256:parsed.source_sha256,
    filename:'fictional.pdf',received_at:stamp},parsed,roster);
 }
 const ids = () => state.shifts.map(x=>[x.date,x.id,x.revision,x.status]).sort();
 const reminders = () => state.notifications.filter(x=>x.type==='SCHEDULED')
   .map(x=>[x.shift.date,x.id,x.due_at,x.status]).sort();
 ingest(old, 'old', '2026-12-04T08:00:00Z');
 const oldIds = ids(), oldReminders = reminders();
 assert.equal(oldIds.length, 2);
 assert.equal(oldReminders.length, 2);
 ingest(next, 'next', '2026-12-05T11:00:00Z');
 const nextIds = ids(), nextReminders = reminders();
 assert.deepEqual(nextIds.slice(0,2), oldIds);
 assert.deepEqual(nextReminders.slice(0,2), oldReminders);
 assert.equal(nextIds.length, 3);
 assert.equal(nextReminders.length, 3);
 for (const [i, bad] of ambiguous.entries()) {
   assert.equal(bad.coverage_complete, false);
   ingest(bad, 'bad-'+i, '2026-12-05T13:00:00Z');
   assert.deepEqual(ids(), nextIds);
   assert.deepEqual(reminders(), nextReminders);
 }
 assert.ok(state.reviews.some(x=>x.category==='IMPORT_NOT_COMPLETE'));
 assert.equal(state.attempts.length,0);
});
