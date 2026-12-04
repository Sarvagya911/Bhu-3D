(() => {
  const topics = [
    ['Features', 'features offer website overview', 'Bhu3D maps land parcels and vertical properties. You can create parcels, generate multi-storey buildings and basements, register units, investigate spatial overlaps, import floor plans, manage property history, subdivide or merge properties, and verify QR property passports.', '/'],
    ['Map workspace', 'map parcel boundary draw edit geojson', 'Use the map workspace to inspect parcels. Staff can create and edit boundaries in Strata Builder, including supported GeoJSON footprints. The no-basemap option lets you work without external map tiles.', '/workspace/'],
    ['3D Explorer', '3d explorer building floor basement rotate opacity section layers', 'Open 3D Explorer to inspect buildings, floors and basements. Use the scene controls for floor isolation, exploded view, opacity and sections. Drag to rotate, right-drag to pan, and scroll to zoom. Click a unit to inspect it.', '/explorer-3d/'],
    ['Property registration', 'register registration approval approve submit unit registry', 'Sign in as staff and open Property Registry. Choose a building, enter the unit details, footprint and elevation bounds, then submit for review. Approval is subject to permissions and spatial validation.', '/registry/'],
    ['Proposed 3D ULPIN', 'ulpin identifier generate generation code checksum', 'The generator creates a proposed Bhu3D identifier for a vertical unit using its parent parcel and unit details. This is a project identifier, not an officially issued government ULPIN or proof of ownership. Use Property Registry for measured-unit approval.', '/ulpin-generator/'],
    ['Floor plan import', 'floor plan import dxf upload conversion', 'Staff can import a supported floor plan from the Floor Plan Import page and review its conversion before using the footprint. DXF support is limited to supported straight-sided geometry; curves or ambiguous drawings may require cleanup.', '/registry/floor-plan/'],
    ['Spatial conflicts', 'conflict overlap spatial audit intersection', 'Spatial Audit helps investigate overlapping property volumes. Conflicts depend on both footprint overlap and elevation overlap. Review the 3D view to understand the affected spaces before correcting the geometry.', '/spatial-audit/'],
    ['Verify a property', 'verify verification passport qr certificate pdf download', 'Use Verify Property to look up a record. A property passport can provide a QR verification link and PDF download when available. Check its current status; a prototype record is not legal proof of ownership.', '/search/'],
    ['Property lifecycle', 'history lifecycle subdivision subdivide merge merging amendment', 'Property lifecycle tools record amendments and support subdivision or merging through review workflows. Use the registry and the selected property record to inspect history and current passport status.', '/registry/restructuring/'],
    ['Staff accounts', 'staff admin login password account permission', 'Sign in through Officer Login. Only the superuser can manage staff accounts. Staff access depends on the permissions assigned. This assistant cannot reveal passwords or change accounts.', '/officer-login/'],
    ['Privacy', 'privacy cookies data personal', 'This help assistant answers from a built-in guide. Questions stay in this page and are not sent to an AI provider or saved by the assistant. See the privacy policy for the rest of the website.', '/privacy/']
  ];
  const root = document.createElement('aside'); root.className = 'bhu-help'; root.setAttribute('aria-label', 'Bhu3D help');
  root.innerHTML = `<button class="bhu-help-launch" type="button" aria-expanded="false" aria-controls="bhu-help-panel" aria-label="Ask Bhu3D" title="Ask Bhu3D"><span class="bhu-help-orb" aria-hidden="true"><span></span><span></span><span></span></span><span class="bhu-help-launch-label">Ask Bhu3D</span></button><section id="bhu-help-panel" hidden aria-label="Website help assistant"><header><div><strong>Bhu3D assistant</strong><small>Instant feature guide · local answers</small></div><button type="button" aria-label="Close assistant">×</button></header><div class="bhu-help-log" role="log" aria-live="polite" aria-relevant="additions"></div><div class="bhu-help-topics"></div><form><label for="bhu-help-question">Ask about a feature</label><div><input id="bhu-help-question" maxlength="400" autocomplete="off" placeholder="How do I import a floor plan?" required><button type="submit">Ask</button></div></form></section>`;
  document.body.append(root);
  const panel=root.querySelector('section'), launch=root.querySelector('.bhu-help-launch'), input=root.querySelector('input'), log=root.querySelector('[role=log]');
  function message(text, user=false, link) { const p=document.createElement('p'); p.className=user?'bhu-help-user':'bhu-help-answer'; p.textContent=text; if(link){const a=document.createElement('a');a.href=link;a.textContent='Open this feature →';p.append(a);} log.append(p); while(log.children.length>30)log.firstChild.remove();log.scrollTop=log.scrollHeight; }
  function close(){panel.hidden=true;launch.setAttribute('aria-expanded','false');launch.focus();}
  launch.onclick=()=>{panel.hidden=!panel.hidden;launch.setAttribute('aria-expanded',String(!panel.hidden));if(!panel.hidden)input.focus();};root.querySelector('header button').onclick=close;
  root.addEventListener('keydown',e=>{if(e.key==='Escape'&&!panel.hidden){e.preventDefault();close();}});
  const history=[];
  message('Hi! Ask me about Bhu3D features and workflows.');
  topics.forEach(t=>{const b=document.createElement('button');b.type='button';b.textContent=t[0];b.onclick=()=>message(t[2],false,t[3]);root.querySelector('.bhu-help-topics').append(b);});
  root.querySelector('form').onsubmit=async e=>{
    e.preventDefault();const q=input.value.trim();if(!q)return;
    message(q,true);input.value='';
    const submit=root.querySelector('form button');submit.disabled=true;submit.textContent='Thinking…';
    try {
      const csrf=document.querySelector('meta[name=csrf-token]')?.content || ''; 
      const response=await fetch('/api/help-chat/',{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':csrf},body:JSON.stringify({message:q,history})});
      const data=await response.json();
      if(!response.ok)throw new Error(data.error || 'AI chat is unavailable.');
      message(data.answer);history.push({role:'user',content:q},{role:'assistant',content:data.answer});if(history.length>12)history.splice(0,history.length-12);
    }catch(error){message(error.message+' You can use a suggested topic above.');}
    finally{submit.disabled=false;submit.textContent='Ask';input.focus();}
  };
})();
