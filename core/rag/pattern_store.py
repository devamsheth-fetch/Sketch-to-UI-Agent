"""
core/rag/pattern_store.py
------------------------
Hardened & Grounded Pattern Library (v2.0). 
Expanded with 20+ Atomic Components and High-Fidelity AI Agent UI building blocks.
All patterns are themed for Dark Mode / Emerald accents.
"""

PATTERN_LIBRARY: dict[str, str] = {
    # ── NAVIGATION & SIDEBAR (MOLECULES) ───────────────────────────────────
    "sidebar-nav": """
// PATTERN: Sidebar with Collapsible Sections & Feed Items
const [sections, setSections] = useState({ chats: true, feed: true });
return (
  <aside className="w-80 h-full flex flex-col bg-[#0D0D0D] text-slate-300 border-r border-white/5">
    <div className="p-8 flex items-center gap-3"><div className="w-10 h-10 bg-emerald-500 rounded-xl flex items-center justify-center text-white font-bold">A1</div><h1 className="text-xl font-bold tracking-tight text-white">ASI:ONE</h1></div>
    <div className="flex-1 overflow-y-auto px-6 space-y-8">
      <div>
        <button onClick={() => setSections({...sections, chats: !sections.chats})} className="w-full flex items-center justify-between py-2 text-[10px] font-black uppercase tracking-[0.2em] opacity-40 hover:opacity-100 transition-all"><span>CHATS</span><ChevronDown size={12} className={sections.chats ? '' : '-rotate-90'} /></button>
        {sections.chats && <div className="mt-4 space-y-2">{/* Render List Items Here */}</div>}
      </div>
    </div>
  </aside>
);
""",

    "list-item-feed": """
// PATTERN: Sidebar List Item (Chat/Feed style)
return (
  <button className="w-full group flex items-start gap-4 p-4 rounded-2xl transition-all hover:bg-white/5 border border-transparent hover:border-white/5">
    <div className="w-10 h-10 rounded-full bg-slate-800 flex-shrink-0 flex items-center justify-center"><User size={20} className="opacity-40" /></div>
    <div className="flex-1 text-left">
      <div className="flex justify-between items-center mb-1">
        <span className="text-sm font-bold text-slate-100 italic">LITERAL_NAME</span>
        <span className="text-[10px] opacity-30">2m ago</span>
      </div>
      <div className="text-xs opacity-40 line-clamp-1">Last message snippet goes here...</div>
    </div>
  </button>
);
""",

    # ── HERO & GREETING ─────────────────────────────────────────────────────
    "hero-greeting": """
// PATTERN: Central Hero Empty State
return (
  <div className="flex flex-col items-center justify-center h-full text-center space-y-8 px-12 animate-in fade-in zoom-in duration-1000">
    <div className="w-24 h-24 rounded-[2rem] bg-gradient-to-tr from-purple-600 to-emerald-400 flex items-center justify-center shadow-[0_0_50px_rgba(16,185,129,0.3)]"><Sparkles size={48} className="text-white animate-pulse" /></div>
    <div className="space-y-4">
      <h1 className="text-5xl font-black tracking-tighter text-white max-w-3xl leading-none">GREETING_TEXT</h1>
      <p className="text-xl font-medium text-slate-400 max-w-xl italic mx-auto">SUB_GREETING_TEXT</p>
    </div>
  </div>
);
""",

    # ── CHAT & INTEGRATED INPUT ─────────────────────────────────────────────
    "chat-window": """
// PATTERN: Wide Chat Window (AI Agent style)
return (
  <div className="flex flex-col h-full bg-[#121212] relative">
    <div className="flex-1 overflow-y-auto p-12 space-y-12">
      <div className="max-w-4xl mx-auto flex gap-8">
        <div className="w-10 h-10 rounded-full bg-emerald-500 shadow-lg shadow-emerald-500/20 flex-shrink-0 flex items-center justify-center"><Sparkles size={20} className="text-white"/></div>
        <div className="flex-1 space-y-4">
          <div className="text-[10px] font-black uppercase tracking-widest text-emerald-500">Agent A</div>
          <p className="text-slate-200 leading-relaxed text-xl font-medium tracking-tight">How can I help you optimize your ASI1 agent logic today?</p>
        </div>
      </div>
    </div>
    <div className="p-12 max-w-5xl mx-auto w-full">
      <div className="relative group bg-[#1A1A1A] border border-white/10 rounded-[2.5rem] p-5 focus-within:border-emerald-500/50 shadow-2xl transition-all">
        <textarea placeholder="Ask anything..." className="w-full bg-transparent border-none outline-none text-slate-200 placeholder:opacity-20 min-h-[50px] max-h-48 px-4 resize-none leading-relaxed text-lg" />
        <div className="flex items-center justify-between mt-4 px-2">
          <div className="flex gap-2"><Paperclip size={20} className="opacity-30 cursor-pointer hover:opacity-100" /><Mic size={20} className="opacity-30 cursor-pointer hover:opacity-100" /><Layers size={20} className="opacity-30 cursor-pointer hover:opacity-100" /></div>
          <button className="bg-emerald-500 p-4 rounded-full text-white shadow-xl hover:scale-110 active:scale-95 transition-all"><ArrowUp size={24} strokeWidth={3} /></button>
        </div>
      </div>
    </div>
  </div>
);
""",

    # ── ATOMIC COMPONENTS (THE 20+ GENERIC SMALL PATTERNS) ────────────────
    "button-primary": '<button className="px-8 py-3.5 bg-emerald-500 hover:bg-emerald-400 text-white text-sm font-black uppercase tracking-widest rounded-2xl shadow-xl shadow-emerald-500/20 active:scale-95 transition-all">LABEL</button>',
    "button-outline": '<button className="px-8 py-3.5 bg-white/5 border border-white/10 hover:bg-white/10 text-white text-sm font-black uppercase tracking-widest rounded-2xl transition-all">LABEL</button>',
    "badge-active": '<span className="px-3 py-1 bg-emerald-500/10 text-emerald-500 text-[10px] font-black uppercase tracking-wider rounded-full border border-emerald-500/20">Active</span>',
    "badge-time": '<span className="text-[10px] opacity-30 font-medium">Just now</span>',
    "avatar-circle": '<div className="w-10 h-10 rounded-full bg-gradient-to-tr from-slate-700 to-slate-800 border border-white/10 flex items-center justify-center text-xs font-bold text-white shadow-inner overflow-hidden">DS</div>',
    "divider-h": '<div className="w-full h-px bg-white/5 my-4"></div>',
    "divider-v": '<div className="h-full w-px bg-white/5 mx-4"></div>',
    "icon-box": '<div className="w-12 h-12 rounded-2xl bg-white/5 flex items-center justify-center text-slate-400 group-hover:text-emerald-500 transition-colors"><Layers size={24} /></div>',
    "card-stat": '<div className="p-6 bg-white/5 border border-white/5 rounded-3xl"><div className="text-[10px] font-black opacity-30 uppercase mb-2">TITLE</div><div className="text-3xl font-black text-white italic">VALUE</div></div>',
    "link-nav": '<a href="#" className="flex items-center gap-3 text-sm font-bold opacity-40 hover:opacity-100 hover:text-emerald-400 transition-all"><Settings size={18} /><span>LABEL</span></a>',
    "progress-linear": '<div className="w-full h-1.5 bg-white/5 rounded-full overflow-hidden"><div className="h-full bg-emerald-500 shadow-[0_0_10px_rgba(16,185,129,0.5)]" style={{width: "40%"}}></div></div>',
    "tooltip-simple": '<div className="absolute bottom-full mb-2 px-3 py-1.5 bg-black border border-white/10 rounded-lg text-[10px] font-bold text-white shadow-2xl whitespace-nowrap">TOOLTIP_TEXT</div>',
    "modal-overlay": '<div className="fixed inset-0 bg-black/80 backdrop-blur-md z-[100] flex items-center justify-center p-8"><div className="w-full max-w-2xl bg-[#1A1A1A] border border-white/10 rounded-[3rem] p-12 shadow-2xl">CONTENT</div></div>',
    "search-input-pill": '<div className="relative flex items-center bg-white/5 border border-white/10 rounded-2xl px-4 py-2.5 focus-within:border-emerald-500/50 transition-all"><Search size={16} className="opacity-30" /><input type="text" placeholder="Search..." className="bg-transparent text-sm outline-none px-3 flex-1 text-white" /></div>',
    "skeleton-item": '<div className="w-full h-12 bg-white/5 rounded-2xl animate-pulse"></div>',
    "toggle-switch": '<div className="w-12 h-6 bg-emerald-500 rounded-full flex items-center px-1 cursor-pointer shadow-inner"><div className="w-4 h-4 bg-white rounded-full shadow-md"></div></div>',
    "rating-stars": '<div className="flex gap-1 text-emerald-500"><Star size={14} fill="currentColor" /><Star size={14} fill="currentColor" /><Star size={14} fill="currentColor" /><Star size={14} className="opacity-30" /></div>',
    "tag-emerald": '<span className="px-3 py-1 bg-emerald-500/20 text-emerald-400 text-[10px] font-black uppercase tracking-widest rounded-lg border border-emerald-500/30">TAG</span>',
    "banner-info": '<div className="w-full p-3 bg-emerald-500/20 border-b border-emerald-500/30 text-center text-[10px] font-black text-emerald-400 tracking-[0.2em] uppercase">Announcement: MISSION SUCCESS</div>',
    "user-profile-bar": '<button className="flex items-center gap-4 p-4 rounded-2xl hover:bg-white/5 transition-all bg-white/5 border border-white/5"> <div className="w-10 h-10 rounded-full bg-slate-700" /> <div className="text-left"> <div className="text-sm font-bold text-white italic">DS</div> <div className="text-[10px] opacity-30">@devam</div> </div> </button>',

    # ── MOLECULES (FORM LOGIC) ──────────────────────────────────────────────
    "searchable-dropdown": """
// PATTERN: Semantic Multi-Select / Searchable Dropdown
// SEMANTICS: Filters integrated with search bar.
const [isOpen, setIsOpen] = useState(false);
const [query, setQuery] = useState('');
const filtered = OPTIONS.filter(o => o.toLowerCase().includes(query.toLowerCase()));
return (
  <div className="relative w-full">
    <button onClick={() => setIsOpen(!isOpen)} className="w-full flex items-center justify-between px-8 py-5 bg-[#1F1F1F] border border-white/10 rounded-[1.5rem] hover:border-emerald-500/50 transition-all text-white font-black italic tracking-wide">
      <span className="opacity-70">{selected || 'SELECT_LABEL'}</span>
      <ChevronDown size={14} className={`transition-transform duration-300 ${isOpen ? 'rotate-180' : ''}`} />
    </button>
    {isOpen && (
      <div className="absolute z-50 top-full mt-4 w-full bg-[#1A1A1A] border border-white/10 rounded-[2rem] shadow-[0_40px_80px_rgba(0,0,0,0.9)] p-6 overflow-hidden animate-in fade-in slide-in-from-top-4 duration-300">
        <div className="flex items-center gap-4 bg-white/5 border border-white/5 rounded-2xl px-5 py-3 mb-6 focus-within:border-emerald-500/50 transition-all">
          <Search size={16} className="opacity-30" /><input type="text" value={query} onChange={e=>setQuery(e.target.value)} autoFocus placeholder="Search..." className="bg-transparent text-sm outline-none flex-1 text-white" />
        </div>
        <div className="max-h-72 overflow-y-auto space-y-2 pr-2 custom-scrollbar">
          {filtered.map(opt => (
            <button key={opt} onClick={() => { setSelected(opt); setIsOpen(false); }} className="w-full text-left px-5 py-4 rounded-xl text-sm transition-all hover:bg-emerald-500/10 hover:text-emerald-400 text-slate-300 font-bold italic">
              {opt}
            </button>
          ))}
        </div>
      </div>
    )}
  </div>
);
""",

    "tab-switcher": """
// PATTERN: Pill Tabs with Sub-lists
const tabs = ['TAB_1', 'TAB_2'];
return (
  <div className="flex flex-col h-full bg-[#0D0D0D] border-l border-white/5">
    <div className="flex p-2 bg-white/5 m-6 rounded-2xl border border-white/5">
      {tabs.map(t => (
        <button key={t} onClick={() => setActive(t)} className={`flex-1 py-3 text-[10px] font-black uppercase tracking-widest rounded-xl transition-all ${active === t ? 'bg-white/10 text-white shadow-xl' : 'opacity-30 hover:opacity-100 hover:bg-white/5'}`}>{t}</button>
      ))}
    </div>
    <div className="flex-1 p-8 pt-0 space-y-8">
      <div className="space-y-4">
        <div className="text-[10px] font-black uppercase tracking-[0.3em] text-emerald-500">SECTION_TITLE</div>
        {SUB_ITEMS.map(it => (
          <div className="flex items-center gap-4 p-4 rounded-3xl bg-white/5 border border-white/5 hover:border-emerald-500/30 transition-all transition-all">
            <div className="w-10 h-10 rounded-2xl bg-white/5 flex items-center justify-center"><User size={18} className="opacity-20" /></div>
            <div className="text-sm font-bold text-slate-100 italic">{it}</div>
          </div>
        ))}
      </div>
    </div>
  </div>
);
""",
    "selection-list": """
// PATTERN: Wide Selection Rectangles (Sketch Mode)
// SEMANTICS: Large targets for selecting agents/groups as shown in sketch.
const targets = ['Person A - new chat', 'Group 1 with person A', 'Direct chat example', 'Agent A'];
return (
  <div className="space-y-3 w-full max-w-2xl mx-auto">
    {targets.map(t => (
      <button key={t} className="w-full p-5 bg-white/5 border border-white/10 rounded-2xl hover:border-emerald-500/50 hover:bg-emerald-500/5 group transition-all text-left flex items-center justify-between">
        <span className="text-sm font-bold text-slate-200 tracking-wide group-hover:text-emerald-400 italic">{t}</span>
        <ArrowRight size={16} className="opacity-0 group-hover:opacity-100 -translate-x-2 group-hover:translate-x-0 transition-all text-emerald-400" />
      </button>
    ))}
  </div>
);
""",

    "selection-grid": """
// PATTERN: Interactive Selection Grid (3x3 or 2x2)
// SEMANTICS: Grid layout for dashboard agent selection.
const agents = ['Human', 'Agent 1', 'Agent 2', 'Agent 3', 'Agent 4', 'Agent 5'];
return (
  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 w-full max-w-5xl mx-auto">
    {agents.map(a => (
      <button key={a} className="aspect-square flex flex-col items-center justify-center p-8 bg-white/5 border border-white/10 rounded-3xl hover:border-emerald-500/50 hover:bg-emerald-500/5 group transition-all space-y-4">
        <div className="w-16 h-16 rounded-2xl bg-slate-800 flex items-center justify-center group-hover:scale-110 transition-transform"><User size={24} className="opacity-40" /></div>
        <span className="text-sm font-bold text-slate-200 tracking-wide italic">{a}</span>
      </button>
    ))}
  </div>
);
""",
}

# Role aliases for hardened retrieval
ROLE_ALIASES: dict[str, str | None] = {
    "sidebar": "sidebar-nav",
    "left-pane": "sidebar-nav",
    "list-item": "list-item-feed",
    "chat-item": "list-item-feed",
    "help-me": "searchable-dropdown",
    "dropdown": "searchable-dropdown",
    "select": "searchable-dropdown",
    "selection-grid": "selection-grid",
    "selection-list": "selection-list",
    "chat-targets": "selection-list",
    "grid": "selection-grid",
    "chat-interface": "chat-window",
    "chat-window": "chat-window",
    "tabs": "tab-switcher",
    "right-pane": "tab-switcher",
    "greeting": "hero-greeting",
    "hero": "hero-greeting",
    "button": "button-primary",
    "primary-btn": "button-primary",
    "outline-btn": "button-outline",
    "badge": "badge-active",
    "avatar": "avatar-circle",
    "divider": "divider-h",
    "icon-box": "icon-box",
    "stat-card": "card-stat",
    "nav-link": "link-nav",
    "progress": "progress-linear",
    "tooltip": "tooltip-simple",
    "modal": "modal-overlay",
    "dialog": "modal-overlay",
    "search-bar": "search-input-pill",
    "skeleton": "skeleton-item",
    "toggle": "toggle-switch",
    "rating": "rating-stars",
    "tag": "tag-emerald",
    "banner": "banner-info",
    "profile": "user-profile-bar",
    "main": None,
}
