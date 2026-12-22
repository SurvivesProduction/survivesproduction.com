
/* Trial claim comes from /data/offer.json so home and the offer page can't disagree. */
SP.offer().then(function (d) {
  var t = d.trialLog;
  if (t.estimatesDone === null || t.estimatesDone === undefined) return;
  var n = t.estimatesDone;
  var how = t.channel ? " (" + t.channel.charAt(0).toLowerCase() + t.channel.slice(1) + ")" : "";
  var txt = n + " estimate" + (n === 1 ? "" : "s") + " done" + how + ". ";
  var link = function () { var a = document.createElement("a"); a.href = "/offer/#trial"; a.textContent = "See the trial log"; return a; };
  var msg = document.getElementById("log-msg"); msg.textContent = txt; msg.appendChild(link());
  document.getElementById("log-tag").className = "tag live"; document.getElementById("log-tag").textContent = "LIVE";
  document.getElementById("log-win").className = "win";
  if (n > 0) document.getElementById("log-stamp").hidden = false;
  var r = document.getElementById("trial-result"); r.textContent = txt; r.appendChild(link());
}).catch(function () {});
