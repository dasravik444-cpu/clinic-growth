/**
 * Clinic Growth robot watchdog - runs on Google's servers, not on the tablet (docs/WATCHDOG.md).
 *
 * The robots write a sign of life into the "Robot Health" tab every 10 minutes. Every 15 minutes this script looks
 * at it and e-mails you when a robot has been silent for 45 minutes (the tablet is off, Termux was closed, the
 * internet is down, or the robot crashed), and once more when it is back. A robot switched off by hand
 * (cg off / cgw off) is not reported.
 *
 * It also e-mails you each robot's summary of the day before at 8:00 India time, to the minute, which the robots write into the "Daily Summary"
 * tab: sent from Google's own mail service, so it reaches your inbox (6 Dec 2026: the summaries sent from the robots'
 * own cold-outreach Gmails went to spam). If a robot wrote no summary by 8:45, you get a mail saying so instead.
 *
 * Set up once: in the Google Sheet, Extensions > Apps Script, paste this whole file over what is there, put your
 * e-mail address into ALERT_TO, Save, then choose the function "setup" at the top and press Run (allow access).
 */
var ALERT_TO = 'your.address@gmail.com';   // where the warnings go
var SILENT_MINUTES = 45;
// Left as the placeholder, the mails go to the Google account that runs setup (the one you are signed in with).
if (ALERT_TO.indexOf('your.address') === 0) ALERT_TO = Session.getEffectiveUser().getEmail();

function setup() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    var f = t.getHandlerFunction();
    if (f === 'checkRobots' || f === 'summariesOnTime') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('checkRobots').timeBased().everyMinutes(15).create();
  ScriptApp.newTrigger('summariesOnTime').timeBased().everyMinutes(1).create();
  checkRobots();
  MailApp.sendEmail(ALERT_TO, 'Clinic Growth watchdog is on',
    'From now on you get an e-mail when a robot has been silent for ' + SILENT_MINUTES + ' minutes, and one when it is back.\n\n' +
    'You also get each robot\'s summary of the day before from here, at 8:00 India time.');
}

function indiaNow() {
  var now = new Date();
  return { day: Utilities.formatDate(now, 'Asia/Kolkata', 'yyyy-MM-dd'), hm: Utilities.formatDate(now, 'Asia/Kolkata', 'HH:mm') };
}

// Every minute, but it only looks at the Sheet from 7:59 to 8:30 India time: the robots write their summary from 7:20
// on, marked "Send at 08:00", and it goes out in the minute 8:00 comes (owner, 6 Dec 2026: "at 8 a.m. dot").
function summariesOnTime() {
  var t = indiaNow();
  if (t.hm < '07:59' || t.hm > '08:30') return;
  mailSummaries();
}

// Every summary row not mailed yet (from the last 3 days) goes to ALERT_TO, then gets the time it was mailed.
// A row with a "Send at" time (column G) waits for that time, India time, on its own day.
function mailSummaries() {
  var t = indiaNow();
  var zone = SpreadsheetApp.getActive().getSpreadsheetTimeZone();
  var sheet = SpreadsheetApp.getActive().getSheetByName('Daily Summary');
  if (!sheet) return;
  var rows = sheet.getDataRange().getValues();
  var oldest = new Date(Date.now() - 3 * 86400 * 1000);
  for (var i = 1; i < rows.length; i++) {
    var subject = String(rows[i][2] || ''), body = String(rows[i][3] || ''), mailed = String(rows[i][5] || '');
    if (!subject || mailed) continue;
    var written = new Date(String(rows[i][4] || '').replace(' ', 'T') + 'Z');
    if (!(written >= oldest)) continue;
    var sendAt = rows[i][6] instanceof Date ? Utilities.formatDate(rows[i][6], zone, 'HH:mm') : String(rows[i][6] || '').trim();
    var day = rows[i][0] instanceof Date ? Utilities.formatDate(rows[i][0], zone, 'yyyy-MM-dd') : String(rows[i][0] || '').trim();
    if (sendAt && day === t.day && t.hm < sendAt) continue;
    MailApp.sendEmail(ALERT_TO, subject, body);
    sheet.getRange(i + 1, 6).setValue(new Date().toISOString());
  }
}

// After 8:45 India time: a robot that wrote no summary today (it was off, the tablet was off, no internet) still
// gets a mail, so a morning without a summary never passes silently (owner, 6 Dec 2026).
function mailMissingSummaries() {
  var now = new Date();
  var hm = Utilities.formatDate(now, 'Asia/Kolkata', 'HH:mm');
  if (hm < '08:45') return;
  var today = Utilities.formatDate(now, 'Asia/Kolkata', 'yyyy-MM-dd');
  var health = SpreadsheetApp.getActive().getSheetByName('Robot Health');
  if (!health) return;
  var summary = SpreadsheetApp.getActive().getSheetByName('Daily Summary');
  var written = {};
  if (summary) {
    summary.getDataRange().getValues().forEach(function (r) {
      var d = r[0] instanceof Date ? Utilities.formatDate(r[0], SpreadsheetApp.getActive().getSpreadsheetTimeZone(), 'yyyy-MM-dd') : String(r[0] || '').trim();
      written[d + '|' + String(r[1] || '').trim()] = true;
    });
  }
  var props = PropertiesService.getScriptProperties();
  var rows = health.getDataRange().getValues();
  for (var i = 1; i < rows.length; i++) {
    var name = String(rows[i][0] || '').trim();
    if (!name || written[today + '|' + name]) continue;
    var key = 'nosummary:' + name + ':' + today;
    if (props.getProperty(key)) continue;
    var cmd = name.indexOf('cgw') >= 0 ? 'cgw' : 'cg';
    var note = String(rows[i][7] || '');
    MailApp.sendEmail(ALERT_TO, 'Clinic Growth ' + name + ': no morning summary today',
      'The ' + name + ' robot has not written its 8:00 summary today.\n\n' +
      'Its last sign of life: ' + rows[i][3] + ' India time' + (note ? ' (' + note + ')' : '') + '.\n' +
      'Last e-mail run: ' + (rows[i][5] || '-') + '\nLast lead search: ' + (rows[i][6] || '-') + '\n\n' +
      'Most likely the robot is off, or the tablet or Termux was off at 8:00. On the tablet, open Termux and type:\n  ' +
      cmd + ' on\nthen\n  ' + cmd + ' status\n\nOnce it runs, it writes the summary by itself and you get it from here.');
    props.setProperty(key, '1');
  }
}

function checkRobots() {
  try { mailSummaries(); } catch (e) { Logger.log('summaries: ' + e); }
  try { mailMissingSummaries(); } catch (e) { Logger.log('missing summaries: ' + e); }
  var sheet = SpreadsheetApp.getActive().getSheetByName('Robot Health');
  if (!sheet) return;
  var rows = sheet.getDataRange().getValues();
  var props = PropertiesService.getScriptProperties();
  var now = Date.now() / 1000;
  for (var i = 1; i < rows.length; i++) {
    var name = String(rows[i][0] || '').trim();
    var beat = Number(rows[i][2] || 0);
    var note = String(rows[i][7] || '');
    if (!name || !beat) continue;
    var key = 'down:' + name;
    var silent = (now - beat) / 60;
    var down = silent > SILENT_MINUTES && note.indexOf('off:') !== 0;
    var wasDown = props.getProperty(key) === '1';
    if (down && !wasDown) {
      MailApp.sendEmail(ALERT_TO, 'Clinic Growth: the ' + name + ' robot has stopped',
        'The ' + name + ' robot has not reported for ' + Math.round(silent) + ' minutes ' +
        '(last sign of life: ' + rows[i][3] + ' India time, while ' + rows[i][4] + ').\n\n' +
        'Likely: the tablet is off or out of battery, Termux was closed, or the internet is down.\n\n' +
        'On the tablet, open Termux and type:\n  ' + (name.indexOf('cgw') >= 0 ? 'cgw' : 'cg') + ' on\n' +
        'then\n  ' + (name.indexOf('cgw') >= 0 ? 'cgw' : 'cg') + ' status\n\n' +
        'You get one more e-mail when it is back.');
      props.setProperty(key, '1');
    } else if (!down && wasDown) {
      MailApp.sendEmail(ALERT_TO, 'Clinic Growth: the ' + name + ' robot is back',
        'The ' + name + ' robot reported again at ' + rows[i][3] + ' India time.');
      props.deleteProperty(key);
    }
  }
}
