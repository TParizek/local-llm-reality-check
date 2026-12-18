var elements = {};
function makeEl(id) {
  if (!elements[id]) {
    elements[id] = {
      id: id,
      innerHTML: "",
      textContent: "",
      hidden: false,
      style: {},
      listeners: {},
      dataset: {},
      classList: { toggle: function() {} },
      setAttribute: function() {},
      getAttribute: function() { return null; },
      querySelectorAll: function() { return []; },
      addEventListener: function(type, fn) { this.listeners[type] = fn; },
    };
  }
  return elements[id];
}
var document = {
  getElementById: makeEl,
  querySelectorAll: function() { return []; },
};
var window = { innerWidth: 1280, innerHeight: 800 };
load("scripts/_extracted.js");
print("smoke OK; summary rendered: " + elements.summary.innerHTML.length + " chars");
print("donut segments: " + (elements.donut.innerHTML.match(/class=\"seg\"/g) || []).length);
print("category bars: " + (elements.catBars.innerHTML.match(/class=\"hbar\"/g) || []).length);
print("matrix cells with data-month: " + (elements.matrixTable.innerHTML.match(/data-month=/g) || []).length);
print("persons rows: " + (elements.personsBody.innerHTML.match(/person-row/g) || []).length);
print("unknowns rows: " + (elements.unknownsBody.innerHTML.match(/<tr>/g) || []).length);
