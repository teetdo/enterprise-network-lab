// Dựng lab trong Cisco Packet Tracer: thiết bị, dây, cấu hình, host, bài thử, lưu .pkt.
// File trong packet-tracer/ do tools/generate.py sinh ra từ tools/build_lab.template.js.
// Cách dùng: docs/build-guide.md. Script chỉ chạy khi workspace đang trống,
// và chỉ ghi 2 file (.pkt, log) vào thư mục lưu mặc định của Packet Tracer.
var LAB = /*DATA*/;

var logLines = [], outDir = "", steps = [], timer = null;

function log(s) { logLines.push(s); }
function saveLog() {
  ipc.systemFileManager().writePlainTextToFile(outDir + "/enterprise-lab-log.txt", logLines.join("\n"));
}
function dev(n) { return ipc.network().getDevice(n); }
function workspace() { return ipc.appWindow().getActiveWorkspace().getLogicalWorkspace(); }
function step(name, waitMs, fn) { steps.push({ name: name, wait: waitMs, fn: fn }); }
function runNext() {
  if (!steps.length) { log("== DONE"); saveLog(); return; }
  var s = steps.shift();
  log("== " + s.name);
  try { s.fn(); } catch (e) { log("EXCEPTION " + e); }
  saveLog();
  timer = setTimeout(runNext, s.wait);
}

// Trả về [status, output]; status 0 = OK
function cli(name, cmd, mode) {
  var r = dev(name).enterCommand(cmd, mode || "");
  return (r && r.length === 2) ? [Number(r[0]), String(r[1])] : [r && r.first !== undefined ? Number(r.first) : -1, r && r.second !== undefined ? String(r.second) : String(r)];
}
function show(name, cmd) { log("--- " + name + "# " + cmd + "\n" + cli(name, cmd, "enable")[1]); }

function addDevice(d) {
  var made = workspace().addDevice(d.type, d.model, d.x, d.y);
  if (!made) { log("FAIL addDevice " + d.name); return; }
  var o = dev(made);
  o.setName(d.name);
  if (d.hwic) {
    o.setPower(false);
    log("hwic " + d.name + " " + o.addModule("0/0", 2, "HWIC-2T"));
    o.setPower(true);
  }
  if (o.skipBoot) o.skipBoot();
}
function addLink(l) {
  if (!workspace().createLink(l[0], l[1], l[2], l[3], l[4])) log("FAIL link " + l.join(" "));
}
function configure(name) {
  var lines = LAB.configs[name], bad = 0;
  cli(name, "!", "global");
  for (var i = 0; i < lines.length; i++) {
    // Qua API, router/switch L3 không tự thoát chế độ con: ép lệnh không thụt dòng về global
    var r = cli(name, lines[i], lines[i].charAt(0) === " " ? "" : "global");
    if (r[0] !== 0 || /^\s*%(?! ?(The key|Generating|LINK|LINEPROTO|SSH))/m.test(r[1])) { bad++; log("CMD " + name + " [" + r[0] + "] " + lines[i] + " => " + r[1]); }
  }
  log(name + ": " + lines.length + " lines, " + bad + " flagged");
}
function save(name) { cli(name, "write memory", "enable"); }

function setHost(h) {
  var o = dev(h.name), p = o.getPort("FastEthernet0");
  if (h.ip === "DHCP") { o.setDhcpFlag(true); return; }
  p.setIpSubnetMask(h.ip, "255.255.255.0");
  o.setDefaultGateway(h.gw);
}
function hostIp(n) { return String(dev(n).getPort("FastEthernet0").getIpAddress()); }

var pcOut = {};
function listen(n, line) {
  pcOut[n] = "";
  (line || dev(n).getCommandPrompt()).registerEvent("outputWritten", null, function (src, args) { pcOut[n] += args.newOutput; });
}
function ping(t) {
  var ip = t.to.indexOf(".") > 0 ? t.to : hostIp(t.to);
  pcOut[t.from] = "";
  t.ip = ip;
  dev(t.from).getCommandPrompt().enterCommand("ping " + ip);
}
function pingResult(t) {
  var m = /Received = (\d+)/.exec(pcOut[t.from] || "");
  var ok = m ? Number(m[1]) > 0 : null;
  log("TEST " + (ok === null ? "NO-RESULT" : ok === t.expect ? "PASS" : "FAIL") + " " + t.from + " -> " + t.to + " (" + t.ip + ") expect " +
      (t.expect ? "reach" : "blocked") + (ok === null ? "\n" + pcOut[t.from] : ", received " + m[1]));
}
function pingRound(label, tests) {
  // Mỗi lượt một PC chỉ chạy một lệnh ping
  while (tests.length) {
    var batch = [], used = {}, rest = [];
    tests.forEach(function (t) { if (used[t.from]) rest.push(t); else { used[t.from] = 1; batch.push(t); } });
    (function (b) {
      step(label, 30000, function () { b.forEach(ping); });
      step(label + " results", 100, function () { b.forEach(pingResult); });
    })(batch);
    tests = rest;
  }
}
function copyTests(list) { return list.map(function (t) { return { from: t[0], to: t[1], expect: t[2] }; }); }
function members(fn) {
  LAB.l3Channels.forEach(function (c) {
    c[3].forEach(function (p, i) { fn(c[0], c[1], c[2], "FastEthernet0/" + p, i === 0); });
  });
}
function each(list, fn) { return function () { list.forEach(fn); }; }

function main() {
  outDir = String(ipc.appWindow().getDefaultFileSaveLocation());
  if (ipc.network().getDeviceCount() > 0) { log("ABORT: workspace is not empty"); saveLog(); return; }
  var names = Object.keys(LAB.configs), vpn = LAB.license;
  step("devices", 8000, each(LAB.devices, addDevice));
  step("links", 3000, each(LAB.links, addLink));
  // License cần trả lời yes/no nên phải gõ trên console, mỗi lần một dòng
  vpn.forEach(function (n) { step("console " + n, 100, function () { listen(n, dev(n).getCommandLine()); }); });
  ["no", "", "enable", "configure terminal", "license boot module c2900 technology-package securityk9", "yes", "end", "write memory"]
    .forEach(function (cmd) {
      step("license: " + cmd, 1500, each(vpn, function (n) { dev(n).getCommandLine().enterCommand(cmd); }));
    });
  step("reload for license", 10000, each(vpn, function (n) {
    log("CONSOLE " + n + "\n" + pcOut[n]);
    dev(n).setPower(false); dev(n).setPower(true); dev(n).skipBoot();
  }));
  step("license check", 100, each(vpn, function (n) { show(n, "show version"); }));
  names.forEach(function (n) { step("configure " + n, 300, function () { configure(n); }); });
  // Trên 3560, port thêm vào EtherChannel trước khi đầu kia sẵn sàng có thể kẹt ở trạng thái suspended
  step("bounce L3 EtherChannels", 20000, function () { members(function (n, po, mode, port) {
    cli(n, "interface " + port, "global"); cli(n, " shutdown"); cli(n, " no shutdown");
  }); });
  step("check L3 EtherChannels", 20000, function () { members(function (n, po, mode, port, first) {
    if (first) show(n, "show etherchannel summary");
    if (cli(n, "show etherchannel summary", "enable")[1].indexOf("Po" + po + "(SD)") < 0) return;
    cli(n, "interface " + port, "global");
    log("REJOIN " + n + " " + port + " " + cli(n, " no channel-group " + po).join(" ") + cli(n, " channel-group " + po + " mode " + mode).join(" "));
  }); });
  step("hosts, wait for STP/OSPF", 90000, each(LAB.hosts, setHost));
  step("renew DHCP", 30000, each(LAB.hosts, function (h) {
    if (h.ip === "DHCP") { dev(h.name).setDhcpFlag(false); dev(h.name).setDhcpFlag(true); }
  }));
  step("host addresses", 100, each(LAB.hosts, function (h) { log("HOST " + h.name + " " + hostIp(h.name)); }));
  step("listen", 100, each(LAB.hosts, function (h) { if (h.name !== "SRV1") listen(h.name); }));
  pingRound("ping", copyTests(LAB.tests));
  LAB.appTests.forEach(function (a) {
    step("app " + a[0] + ": " + a[1], 25000, function () { pcOut[a[0]] = ""; dev(a[0]).getCommandPrompt().enterCommand(a[1]); });
    step("app result", 100, function () {
      log("APP " + (pcOut[a[0]].indexOf(a[2]) >= 0 ? "PASS " : "FAIL ") + a[0] + " " + a[1] + " expect '" + a[2] + "' got: " + pcOut[a[0]]);
    });
  });
  LAB.shows.forEach(function (s) { step("show " + s[0], 100, function () { show(s[0], s[1]); }); });
  step("save configs", 2000, each(names, save));
  step("save pkt", 5000, function () { ipc.appWindow().fileSaveAsNoPrompt(outDir + "/enterprise-network-lab.pkt", false); });
  // Sau khi đã lưu .pkt: tắt thiết bị để thử dự phòng. Thay đổi này không nằm trong file .pkt.
  LAB.failover.forEach(function (f) {
    step("FAILOVER " + f[0], 60000, function () { dev(f[1]).setPower(false); });
    pingRound("failover ping", copyTests(f[2]));
  });
  runNext();
}
function cleanUp() { if (timer) clearTimeout(timer); }
