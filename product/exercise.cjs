module.exports = async ({ click, choose, view, dl, A, rec }) => {
  let z = (await dl()).results;
  A(z.rt.every((x) => x === null));
  await choose("choice", -10);
  await click("commit");
  z = (await dl()).results;
  A.equal(z.manual.rows[0].net, null);
  A.equal(z.manual.soc, 0.25);
  await click("commit");
  z = (await dl()).results;
  A.equal(z.rt[0], 197.59);
  A.equal(z.rt[1], null);
  await click("fee", 2);
  A.equal((await dl()).results.hour, 0);
  await click("_reset");
  await click("finish");
  await view("settled");
  z = (await dl()).results;
  A.deepEqual(
    [z.fixed, z.ordinary, z.aware].map((x) => x.net.toFixed(2)),
    ["-17.05", "54.22", "48.23"],
  );
  A.equal(z.manual.soc, 0.5);
  await click("undo");
  A.equal((await dl()).results.hour, 23);
  await click("_tab", "stress");
  await click("example", "2024-12-05");
  A.equal((await dl()).results.sensitivity[2].aware.toFixed(2), "-28.66");
  await click("_tab", "ledger");
  await click("rule", "aware");
  await view("fees");
  rec.benchmark = ["54.22", "48.23", "-28.66"];
};
