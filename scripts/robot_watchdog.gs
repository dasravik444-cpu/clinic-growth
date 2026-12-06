/**
 * Clinic Growth robot watchdog - runs on Google's servers, not on the tablet (docs/WATCHDOG.md).
 *
 * The robots write a sign of life into the "Robot Health" tab every 10 minutes. Every 15 minutes this script looks
 * at it and e-mails you when a robot has been silent for 45 minutes (the tablet is off, Termux was closed, the
 * internet is down, or the robot crashed), and once more when it is back. A robot switched off by hand
 * (cg off / cgw off) is not reported.
 *
 * It also e-mails you each robot's morning summary (8:00 India time), which the robots write into the "Daily Summary"
 * tab: sent from Google's own mail service, so it reaches your inbox (6 Dec 2026: the summaries sent from the robots'
 * own cold-outreach Gmails went to spam).
 *
 * Set up once: in the Google Sheet, Extensions > Apps Script, paste this whole file over what is there, put your
 * e-mail address into ALERT_TO, Save, then choose the function "setup" at the top and press Run (allow access).
 */
var ALERT_TO = 'your.address@gmail.com';   // where the warnings go
var SILENT_MINUTES = 45;

function setup() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'checkRobots') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('checkRobots').timeBased().everyMinutes(15).create();
  checkRobots();
  MailApp.sendEmail(ALERT_TO, 'Clinic Growth watchdog is on',
    'From now on you get an e-mail when a robot has been silent for ' + SILENT_MINUTES + ' minutes, and one when it is back.\n\n' +
    'You also get each robot\'s morning summary from here, a few minutes after 8:00 India time.');
}

// Every summary row not mailed yet (from the last 3 days) goes to ALERT_TO, then gets the time it was mailed.
function mailSummaries() {
  var sheet = SpreadsheetApp.getActive().getSheetByName('Daily Summary');
  if (!sheet) return;
  var rows = sheet.getDataRange().getValues();
  var oldest = new Date(Date.now() - 3 * 86400 * 1000);
  for (var i = 1; i < rows.length; i++) {
    var subject = String(rows[i][2] || ''), body = String(rows[i][3] || ''), mailed = String(rows[i][5] || '');
    if (!subject || mailed) continue;
    var written = new Date(String(rows[i][4] || '').replace(' ', 'T') + 'Z');
    if (!(written >= oldest)) continue;
    MailApp.sendEmail(ALERT_TO, subject, body);
    sheet.getRange(i + 1, 6).setValue(new Date().toISOString());
  }
}

function checkRobots() {
  try { mailSummaries(); } catch (e) { Logger.log('summaries: ' + e); }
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
