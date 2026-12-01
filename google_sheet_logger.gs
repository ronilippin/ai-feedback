// Paste this into your Google Sheet: Extensions > Apps Script.
// Change TOKEN to any secret text, and put the same text in log_token in the Streamlit Secrets.
// The app uses this script for two things:
//   doPost: adds a row for every feedback request (who, which assignment, which model, when)
//   doGet:  tells the app how many successful requests a student made for an assignment (for the limit)
const TOKEN = 'change-me';
const HEADER = ['Time', 'Student ID', 'Assignment #', 'Assignment', 'File', 'Model', 'Status'];

function sheet_() {
  const sheet = SpreadsheetApp.getActiveSpreadsheet().getSheets()[0];
  if (sheet.getLastRow() === 0) sheet.appendRow(HEADER);
  return sheet;
}

function json_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

function doPost(e) {
  const d = JSON.parse(e.postData.contents);
  if (d.token !== TOKEN) return json_({ error: 'forbidden' });
  sheet_().appendRow([d.time, "'" + d.student_id, d.assignment_no, d.assignment, d.file_name, d.model, d.status]);
  return json_({ ok: true });
}

function doGet(e) {
  const p = e.parameter;
  if (p.token !== TOKEN) return json_({ error: 'forbidden' });
  const rows = sheet_().getDataRange().getValues();
  let count = 0;
  for (let i = 1; i < rows.length; i++) {
    const r = rows[i];
    if (String(r[1]) === String(p.student_id) && String(r[2]) === String(p.assignment_no) &&
        String(r[6]).indexOf('ok') === 0) {
      count++;
    }
  }
  return json_({ count: count });
}
