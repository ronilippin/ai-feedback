// מדביקים את הקוד הזה בגיליון Google: תוספים (Extensions) -> Apps Script
// משנים את TOKEN למחרוזת סודית, וכותבים אותה גם ב-log_token ב-Secrets של Streamlit.
const TOKEN = 'change-me';

function doPost(e) {
  const data = JSON.parse(e.postData.contents);
  if (data.token !== TOKEN) {
    return ContentService.createTextOutput('forbidden');
  }
  const sheet = SpreadsheetApp.getActiveSpreadsheet().getSheets()[0];
  if (sheet.getLastRow() === 0) {
    sheet.appendRow(['זמן', 'מספר זהות', 'מטלה', 'קובץ', 'מודל', 'סטטוס']);
  }
  sheet.appendRow([data.time, "'" + data.student_id, data.assignment, data.file_name, data.model, data.status]);
  return ContentService.createTextOutput('ok');
}
