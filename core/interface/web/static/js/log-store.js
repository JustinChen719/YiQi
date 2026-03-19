export function createLogStore(maxEntries) {
  const limit = Number(maxEntries) > 0 ? Number(maxEntries) : 200;
  const entries = [];

  function prepend(entry) {
    entries.unshift(entry);
    if (entries.length > limit) {
      entries.length = limit;
    }
    return entries;
  }

  function clear() {
    entries.length = 0;
  }

  return {
    prepend,
    clear,
    getEntries() {
      return entries;
    },
  };
}
