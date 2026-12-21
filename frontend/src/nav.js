export const openMachine = (id) => { location.hash = `#/machine/${encodeURIComponent(id)}` }
export const openConsole = (id) => { location.hash = `#/console/${encodeURIComponent(id)}` }
export const openPlant = (name) => { location.hash = name ? `#/plant/${encodeURIComponent(name)}` : '#/plant' }
