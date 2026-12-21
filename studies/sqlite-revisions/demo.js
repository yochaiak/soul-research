(function () {
  'use strict';

  const controls = document.getElementById('controls');
  const revision = document.getElementById('revision');
  const measure = document.getElementById('measure');
  const format = new Intl.NumberFormat('en');
  const descriptions = {
    json_bytes: 'Aggregate SQL returns fewer bytes for the checked interval. Row-wise replay does part of its accounting in the host language.',
    rows: 'The ordinary SQL path aggregates the audited interval inside SQLite and returns one row.',
    vm_callbacks: 'The row-wise path does less SQLite VM work here. Its host-side replay, serialization and source verification are separate costs.'
  };

  function draw() {
    const row = globalThis.sqliteRevisionMeasurements[revision.value];
    const metric = measure.value;
    const paths = ['fresh', 'replay', 'ordinary'];
    const maximum = Math.max(...paths.map(path => row[path][metric]));
    for (const path of paths) {
      const value = row[path][metric];
      document.getElementById(`${path}-value`).textContent = format.format(value);
      const meter = document.getElementById(`${path}-meter`);
      meter.max = maximum;
      meter.value = value;
    }
    document.getElementById('meter-note').textContent = descriptions[metric];
  }

  controls.addEventListener('change', draw);
  draw();
  controls.disabled = false;
}());
