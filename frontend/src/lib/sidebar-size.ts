export const SIDEBAR = {defaultWidth:250,min:210,max:360,collapsed:64,hysteresis:12,step:10} as const;
export const SIDEBAR_STORAGE_KEY='ipshakti-sidebar-layout';
export type SidebarLayout={width:number;collapsed:boolean};
export function clampSidebarWidth(width:number){return Math.min(SIDEBAR.max,Math.max(SIDEBAR.min,width));}
export function readSidebarLayout(value:string|null):SidebarLayout {
  try {
    const saved=JSON.parse(value??'null');
    if(saved&&typeof saved.width==='number'&&Number.isFinite(saved.width)&&typeof saved.collapsed==='boolean')
      return {width:clampSidebarWidth(saved.width),collapsed:saved.collapsed};
  } catch { /* Invalid or unavailable browser storage falls back to the default. */ }
  return {width:SIDEBAR.defaultWidth,collapsed:false};
}
export function dragSidebarWidth(raw:number,collapsed:boolean):{width:number;collapsed:boolean} {
  if(raw<SIDEBAR.min||(collapsed&&raw<SIDEBAR.min+SIDEBAR.hysteresis))return {width:SIDEBAR.collapsed,collapsed:true};
  return {width:clampSidebarWidth(raw),collapsed:false};
}
