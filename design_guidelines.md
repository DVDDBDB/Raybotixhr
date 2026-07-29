{
  "design_system_name": "CalmOps HR (Light, dense, enterprise)",
  "brand_attributes": [
    "Calm + precise (reduces HR mistakes)",
    "High-density without feeling cramped (Linear/Attio-like)",
    "Trustworthy + audit-friendly (timestamps, timelines, print views)",
    "Multi-company scalable navigation"
  ],
  "visual_direction": {
    "style_fusion": [
      "Layout principle: Linear (quiet chrome, strong hierarchy, keyboard-first patterns)",
      "Information architecture: Notion (modular pages, progressive disclosure)",
      "CRM polish: Attio (AI as an embedded panel, not a floating chatbot)",
      "Tables: Stripe-like (sticky headers, dense rows, clear alignment)"
    ],
    "light_theme_default": true,
    "dark_mode": "Supported via shadcn tokens; ship light by default. Dark mode should keep the same semantic colors but reduce chroma and increase contrast."
  },
  "typography": {
    "google_fonts_to_add": [
      {
        "family": "Space Grotesk",
        "weights": ["400", "500", "600", "700"],
        "usage": "Headings, navigation, table headers, KPI numbers"
      },
      {
        "family": "Figtree",
        "weights": ["400", "500", "600"],
        "usage": "Body, forms, helper text, long reading (policies)"
      }
    ],
    "font_pairing": {
      "display": "Space Grotesk",
      "body": "Figtree",
      "mono": "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', 'Courier New', monospace"
    },
    "text_size_hierarchy": {
      "h1": "text-4xl sm:text-5xl lg:text-6xl",
      "h2": "text-base md:text-lg",
      "body": "text-sm md:text-base",
      "small_accent": "text-xs md:text-sm"
    },
    "type_rules": [
      "Use tighter tracking for headings: tracking-[-0.02em] on H1/H2; keep body tracking-normal.",
      "Use tabular numbers for payroll + analytics: add Tailwind class tabular-nums to numeric cells.",
      "Long-form policy editor: max-w-[78ch] reading column inside a wider page; keep left-aligned."
    ]
  },
  "color_system": {
    "notes": [
      "No purple for AI/chat surfaces. Use muted teal/sage + ink neutrals.",
      "Prefer warm off-white canvas to reduce glare.",
      "Use semantic tokens for states (success/warn/danger) and keep them muted but AA compliant."
    ],
    "palette_hex": {
      "canvas": "#FBFBF7",
      "surface": "#FFFFFF",
      "surface_2": "#F3F6F4",
      "ink": "#0B1412",
      "ink_2": "#24302D",
      "muted_text": "#5B6B66",
      "border": "#DDE5E1",
      "primary_teal": "#0F766E",
      "primary_teal_hover": "#0B5F59",
      "primary_teal_soft": "#D7F2EE",
      "accent_sage": "#2F6F5E",
      "accent_peach": "#F2B8A2",
      "warn": "#B45309",
      "warn_soft": "#FDE7C7",
      "danger": "#B42318",
      "danger_soft": "#FEE4E2",
      "success": "#067647",
      "success_soft": "#D1FADF",
      "focus_ring": "#0F766E"
    },
    "gradients": {
      "allowed_usage": [
        "Hero/header background only (max 20% viewport)",
        "Decorative top border glow behind PageHeader (very subtle)",
        "Never on cards/tables/text-heavy areas"
      ],
      "gradient_recipes": [
        {
          "name": "calm-header-wash",
          "css": "radial-gradient(1200px 600px at 10% 0%, rgba(15,118,110,0.10) 0%, rgba(15,118,110,0.00) 55%), radial-gradient(900px 500px at 90% 10%, rgba(242,184,162,0.10) 0%, rgba(242,184,162,0.00) 60%)",
          "note": "Use only behind top PageHeader area; keep content on solid surface."
        }
      ]
    },
    "shadcn_tokens_hsl": {
      "instructions": "Update /app/frontend/src/index.css :root tokens to match these HSL values (keep .dark section but adjust later if needed).",
      "root": {
        "--background": "48 33% 97%",
        "--foreground": "160 25% 6%",
        "--card": "0 0% 100%",
        "--card-foreground": "160 25% 6%",
        "--popover": "0 0% 100%",
        "--popover-foreground": "160 25% 6%",
        "--primary": "174 78% 26%",
        "--primary-foreground": "0 0% 98%",
        "--secondary": "150 18% 95%",
        "--secondary-foreground": "160 25% 10%",
        "--muted": "150 18% 95%",
        "--muted-foreground": "160 10% 35%",
        "--accent": "150 18% 95%",
        "--accent-foreground": "160 25% 10%",
        "--destructive": "4 74% 40%",
        "--destructive-foreground": "0 0% 98%",
        "--border": "155 16% 88%",
        "--input": "155 16% 88%",
        "--ring": "174 78% 26%",
        "--radius": "0.75rem"
      },
      "charts": {
        "--chart-1": "174 78% 26%",
        "--chart-2": "160 55% 32%",
        "--chart-3": "28 70% 55%",
        "--chart-4": "43 74% 56%",
        "--chart-5": "4 74% 40%"
      }
    }
  },
  "spacing_and_grid": {
    "app_shell": {
      "layout": "Sidebar (collapsible) + top bar + content",
      "max_content_width": "max-w-[1400px] for dense pages; policies editor uses max-w-[1100px] with reading column",
      "page_padding": "px-4 sm:px-6 lg:px-8 py-5",
      "section_spacing": "space-y-6 (dense pages) / space-y-8 (editor pages)",
      "card_padding": "p-4 sm:p-5",
      "table_density": "Use compact rows: py-2.5 for cells; header py-2"
    },
    "responsive_rules": [
      "Mobile-first: sidebar becomes Sheet/Drawer; top bar keeps company switcher + notifications.",
      "Use sticky table headers on desktop; on mobile switch to card list view.",
      "Kanban: horizontal scroll on mobile with snap; list view default on small screens."
    ]
  },
  "components": {
    "shadcn_component_paths": {
      "button": "/app/frontend/src/components/ui/button.jsx",
      "badge": "/app/frontend/src/components/ui/badge.jsx",
      "card": "/app/frontend/src/components/ui/card.jsx",
      "table": "/app/frontend/src/components/ui/table.jsx",
      "tabs": "/app/frontend/src/components/ui/tabs.jsx",
      "dialog": "/app/frontend/src/components/ui/dialog.jsx",
      "drawer": "/app/frontend/src/components/ui/drawer.jsx",
      "sheet": "/app/frontend/src/components/ui/sheet.jsx",
      "dropdown_menu": "/app/frontend/src/components/ui/dropdown-menu.jsx",
      "command": "/app/frontend/src/components/ui/command.jsx",
      "select": "/app/frontend/src/components/ui/select.jsx",
      "popover": "/app/frontend/src/components/ui/popover.jsx",
      "calendar": "/app/frontend/src/components/ui/calendar.jsx",
      "tooltip": "/app/frontend/src/components/ui/tooltip.jsx",
      "scroll_area": "/app/frontend/src/components/ui/scroll-area.jsx",
      "resizable": "/app/frontend/src/components/ui/resizable.jsx",
      "sonner_toast": "/app/frontend/src/components/ui/sonner.jsx",
      "input": "/app/frontend/src/components/ui/input.jsx",
      "textarea": "/app/frontend/src/components/ui/textarea.jsx",
      "checkbox": "/app/frontend/src/components/ui/checkbox.jsx",
      "switch": "/app/frontend/src/components/ui/switch.jsx",
      "separator": "/app/frontend/src/components/ui/separator.jsx",
      "breadcrumb": "/app/frontend/src/components/ui/breadcrumb.jsx",
      "pagination": "/app/frontend/src/components/ui/pagination.jsx",
      "skeleton": "/app/frontend/src/components/ui/skeleton.jsx"
    },
    "reusable_primitives_to_build": {
      "PageHeader": {
        "purpose": "Title + breadcrumb + primary actions + secondary filters",
        "layout": "Left: title/description; Right: action cluster; optional bottom row for filters",
        "classes": "sticky top-0 z-20 bg-[hsl(var(--background))]/85 backdrop-blur supports-[backdrop-filter]:bg-[hsl(var(--background))]/70 border-b",
        "data_testid": "page-header"
      },
      "StatCard": {
        "purpose": "KPI tiles on dashboard/analytics",
        "classes": "rounded-xl border bg-card p-4 sm:p-5 shadow-[0_1px_0_rgba(16,24,40,0.04)]",
        "data_testid": "stat-card"
      },
      "TaskCard": {
        "purpose": "Upcoming follow-ups, next action, priority",
        "classes": "rounded-xl border bg-card p-4 hover:bg-[hsl(var(--accent))] transition-colors",
        "data_testid": "task-card"
      },
      "PriorityBadge": {
        "purpose": "P0/P1/P2 priority",
        "implementation": "Use <Badge> variants with semantic colors",
        "variants": {
          "p0": "bg-[color:var(--danger-soft)] text-[color:var(--danger)] border-transparent",
          "p1": "bg-[color:var(--warn-soft)] text-[color:var(--warn)] border-transparent",
          "p2": "bg-[color:var(--primary-teal-soft)] text-[color:var(--primary-teal)] border-transparent"
        },
        "data_testid": "priority-badge"
      },
      "StageBadge": {
        "purpose": "Recruitment stage label",
        "rules": "Stages must be color-consistent across Kanban, list, and candidate drawer.",
        "data_testid": "stage-badge"
      },
      "TimelineItem": {
        "purpose": "Candidate timeline + onboarding/offboarding audit trail",
        "layout": "Left rail with dot; right content with timestamp + actor + note",
        "classes": "grid grid-cols-[16px_1fr] gap-3",
        "data_testid": "timeline-item"
      },
      "EmptyState": {
        "purpose": "No candidates/tasks/policies",
        "content": "Short explanation + primary CTA + optional secondary link",
        "classes": "rounded-xl border bg-card p-8 text-center sm:text-left",
        "data_testid": "empty-state"
      },
      "DataTable": {
        "purpose": "Candidates, employees, payroll runs",
        "rules": [
          "Sticky header on desktop",
          "Row hover highlight",
          "Inline edit for stage/follow-up date",
          "Bulk select with action bar"
        ],
        "classes": "rounded-xl border bg-card overflow-hidden",
        "data_testid": "data-table"
      }
    }
  },
  "page_blueprints": {
    "login": {
      "layout": "Split layout on desktop: left brand panel (subtle texture), right login card; on mobile single column.",
      "components": ["Card", "Input", "Button", "Checkbox"],
      "microcopy": "Use calm, professional tone. Show role hint only after login.",
      "data_testids": ["login-email-input", "login-password-input", "login-submit-button"]
    },
    "global_dashboard": {
      "layout": "Top: PageHeader with global filters (date range, priority). Body: 2-col on desktop (Tasks + Activity), 1-col on mobile.",
      "sections": [
        "KPI row (StatCard): candidates needing follow-up, interviews today, onboarding in progress, payroll due",
        "Upcoming Tasks list (TaskCard) with priority + next action",
        "Candidates table (DataTable) with company column + follow-up date",
        "Mini analytics (Recharts)"
      ]
    },
    "company_workspace": {
      "layout": "Company-scoped nav tabs: Recruitment / Onboarding / Policies / Training / Offboarding / Payroll",
      "key_pattern": "Company switcher always visible in sidebar + top bar; show company avatar + industry tag."
    },
    "recruitment": {
      "layout": "Tabs: Kanban | List. Right side: Candidate detail Drawer with timeline + AI email panel.",
      "kanban": {
        "columns": ["Sourced", "Screening", "Interview", "Offer", "Hired", "Rejected"],
        "interaction": "Drag/drop with optimistic UI; on drop show Sonner toast with Undo.",
        "mobile": "Default to List view; Kanban becomes horizontal scroll with snap."
      },
      "candidate_drawer": {
        "sections": [
          "Header: name, role, stage, priority",
          "Next action + follow-up date (Calendar popover)",
          "Timeline (TimelineItem)",
          "AI Email Draft panel (stage-based templates + CC recipients)"
        ]
      }
    },
    "onboarding": {
      "layout": "Left: onboarding checklist; Right: document drafts + email send panel.",
      "rules": [
        "Every step is timestamped and shows actor",
        "Next follow-up date required for incomplete steps",
        "Upcoming tasks feed pulls from these follow-ups"
      ]
    },
    "policies": {
      "layout": "Two-pane: left policy list + versions; right editor.",
      "editor": "Use textarea/editor-like styling; show version history in Drawer.",
      "rules": "Keep reading area solid background; no gradients."
    },
    "training": {
      "layout": "Programs list + create; bulk email to staff/new hires.",
      "bulk_actions": "Selection bar appears when staff selected; show recipients count + CC list."
    },
    "offboarding": {
      "layout": "Exit checklist + letters; timeline audit.",
      "risk": "Danger actions (terminate, delete) require AlertDialog with typed confirmation."
    },
    "payroll_india": {
      "layout": "Tabs: Employees | Run Payroll | Reports. Dense employee table with PF/ESI/TDS columns.",
      "print_views": [
        "Payslip print (employee)",
        "Bank payment report print (company)"
      ],
      "rules": [
        "Use tabular-nums",
        "Sticky header + column alignment",
        "Export/Print buttons in PageHeader"
      ]
    },
    "analytics": {
      "layout": "Filters row (date range, company, staff). KPI row + charts + activity table.",
      "charts": "Use Recharts with muted palette; avoid neon."
    },
    "admin": {
      "layout": "Users table + role management; Settings for templates/tax config.",
      "danger_zone": "Separate card with red-tinted background; destructive actions require AlertDialog."
    }
  },
  "motion_and_microinteractions": {
    "principles": [
      "Motion communicates state change (save, move, assign) not decoration.",
      "Prefer 120–180ms for hover/focus; 180–240ms for drawers/dialogs.",
      "Respect prefers-reduced-motion."
    ],
    "framer_motion_usage": {
      "where": [
        "Kanban card lift on drag",
        "Drawer entrance (x translate + opacity)",
        "StatCard count-up (optional, subtle)",
        "TaskCard hover (y:-1 + shadow)"
      ],
      "do_not": ["Do not animate layout constantly; avoid jitter in dense tables."]
    },
    "hover_focus_states": {
      "buttons": "hover:brightness-[0.98] active:scale-[0.98] transition-[background-color,box-shadow,filter]",
      "rows": "hover:bg-[hsl(var(--accent))] transition-colors",
      "focus": "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[hsl(var(--ring))] focus-visible:ring-offset-2"
    }
  },
  "data_density_patterns": {
    "tables": [
      "Sticky header: use position: sticky; top aligned under PageHeader.",
      "Column alignment: numbers right-aligned; dates centered; names left.",
      "Inline edit: stage via Select; follow-up via Calendar Popover.",
      "Bulk select: Checkbox column + action bar (bottom sticky)."
    ],
    "kanban": [
      "Cards show only essentials: name, role, stage, next action date, priority.",
      "Secondary info in hover-card or drawer."
    ]
  },
  "accessibility": {
    "wcag": "AA",
    "rules": [
      "All interactive elements must have visible focus ring.",
      "Do not rely on color alone for stage/priority—include label text.",
      "Touch targets >= 40px height for primary actions on mobile.",
      "Use aria-label for icon-only buttons."
    ]
  },
  "testing_attributes": {
    "global_rule": "All interactive and key informational elements MUST include data-testid (kebab-case).",
    "examples": [
      "data-testid=\"company-switcher\"",
      "data-testid=\"recruitment-kanban-toggle\"",
      "data-testid=\"candidate-followup-date\"",
      "data-testid=\"ai-email-generate-button\"",
      "data-testid=\"payroll-print-bank-report-button\"",
      "data-testid=\"admin-delete-company-button\""
    ]
  },
  "print_styles": {
    "requirements": [
      "Create print CSS for payslip and bank report: remove sidebar/topbar, set white background, ensure black text.",
      "Use @media print to hide non-print UI and set page margins.",
      "Use a dedicated PrintLayout wrapper with data-testid=\"print-view\"."
    ]
  },
  "images": {
    "image_urls": [
      {
        "category": "login_brand_panel",
        "description": "Professional HR/office vibe image used subtly (low opacity overlay or small thumbnail).",
        "urls": [
          "https://images.unsplash.com/photo-1573497161223-d9c42d7b0bad?crop=entropy&cs=srgb&fm=jpg&ixlib=rb-4.1.0&q=85",
          "https://images.unsplash.com/photo-1581090698407-7d93959da202?crop=entropy&cs=srgb&fm=jpg&ixlib=rb-4.1.0&q=85",
          "https://images.unsplash.com/photo-1618544976420-1f213fcf2052?crop=entropy&cs=srgb&fm=jpg&ixlib=rb-4.1.0&q=85"
        ]
      },
      {
        "category": "subtle_texture",
        "description": "Paper/plaster texture for very subtle background (opacity 0.06–0.10) behind canvas.",
        "urls": [
          "https://images.unsplash.com/photo-1604147706283-d7119b5b822c?crop=entropy&cs=srgb&fm=jpg&ixlib=rb-4.1.0&q=85",
          "https://images.unsplash.com/photo-1601662528567-526cd06f6582?crop=entropy&cs=srgb&fm=jpg&ixlib=rb-4.1.0&q=85"
        ]
      }
    ]
  },
  "libraries_and_scaffolds": {
    "already_available": ["TailwindCSS", "shadcn/ui", "lucide-react", "recharts", "framer-motion"],
    "recommended_usage": {
      "recharts": {
        "charts": ["Bar (calls/interviews)", "Line (weekly throughput)", "Stacked bar (stage counts)"],
        "palette": "Use chart tokens from index.css; keep gridlines subtle: stroke=hsl(var(--border))."
      },
      "framer_motion": {
        "scaffold_js": "Use motion.div with initial={{opacity:0,y:6}} animate={{opacity:1,y:0}} transition={{duration:0.18}}; wrap with prefers-reduced-motion check."
      }
    }
  },
  "instructions_to_main_agent": [
    "Remove CRA default styles in /app/frontend/src/App.css (it currently centers and uses dark header). Replace with minimal App wrapper styles only; do NOT center align the app container.",
    "Update /app/frontend/src/index.css tokens to the CalmOps palette (HSL tokens provided). Add Google Fonts import for Space Grotesk + Figtree.",
    "Implement an AppShell: Sidebar + Topbar + Content. Sidebar includes Company Switcher (DropdownMenu/Command) and scalable nav groups.",
    "Build reusable primitives: PageHeader, StatCard, TaskCard, PriorityBadge, StageBadge, TimelineItem, EmptyState, DataTable (JS files, named exports).",
    "Recruitment: Kanban + List toggle (Tabs). Candidate detail uses Drawer; AI email draft is an embedded panel with templates + CC recipients.",
    "Onboarding/Offboarding: checklist with timestamps + next follow-up date (Calendar).",
    "Payroll: dense table + print views with @media print.",
    "Every interactive element and key info must include data-testid (kebab-case).",
    "Use Sonner for toasts; show Undo for Kanban moves and template changes.",
    "Avoid gradients except the subtle PageHeader wash (max 20% viewport)."
  ],
  "component_path": {
    "shadcn_ui": "/app/frontend/src/components/ui/",
    "css_tokens": "/app/frontend/src/index.css",
    "app_css_to_clean": "/app/frontend/src/App.css"
  },
  "general_ui_ux_design_guidelines_appendix": "<General UI UX Design Guidelines>  \n    - You must **not** apply universal transition. Eg: `transition: all`. This results in breaking transforms. Always add transitions for specific interactive elements like button, input excluding transforms\n    - You must **not** center align the app container, ie do not add `.App { text-align: center; }` in the css file. This disrupts the human natural reading flow of text\n   - NEVER: use AI assistant Emoji characters like`🤖🧠💭💡🔮🎯📚🎭🎬🎪🎉🎊🎁🎀🎂🍰🎈🎨🎰💰💵💳🏦💎🪙💸🤑📊📈📉💹🔢🏆🥇 etc for icons. Always use **FontAwesome cdn** or **lucid-react** library already installed in the package.json\n\n **GRADIENT RESTRICTION RULE**\nNEVER use dark/saturated gradient combos (e.g., purple/pink) on any UI element.  Prohibited gradients: blue-500 to purple 600, purple 500 to pink-500, green-500 to blue-500, red to pink etc\nNEVER use dark gradients for logo, testimonial, footer etc\nNEVER let gradients cover more than 20% of the viewport.\nNEVER apply gradients to text-heavy content or reading areas.\nNEVER use gradients on small UI elements (<100px width).\nNEVER stack multiple gradient layers in the same viewport.\n\n**ENFORCEMENT RULE:**\n    • Id gradient area exceeds 20% of viewport OR affects readability, **THEN** use solid colors\n\n**How and where to use:**\n   • Section backgrounds (not content backgrounds)\n   • Hero section header content. Eg: dark to light to dark color\n   • Decorative overlays and accent elements only\n   • Hero section with 2-3 mild color\n   • Gradients creation can be done for any angle say horizontal, vertical or diagonal\n\n- For AI chat, voice application, **do not use purple color. Use color like light green, ocean blue, peach orange etc**\n\n</Font Guidelines>\n\n- Every interaction needs micro-animations - hover states, transitions, parallax effects, and entrance animations. Static = dead. \n   \n- Use 2-3x more spacing than feels comfortable. Cramped designs look cheap.\n\n- Subtle grain textures, noise overlays, custom cursors, selection states, and loading animations: separates good from extraordinary.\n   \n- Before generating UI, infer the visual style from the problem statement (palette, contrast, mood, motion) and immediately instantiate it by setting global design tokens (primary, secondary/accent, background, foreground, ring, state colors), rather than relying on any library defaults. Don't make the background dark as a default step, always understand problem first and define colors accordingly\n    Eg: - if it implies playful/energetic, choose a colorful scheme\n           - if it implies monochrome/minimal, choose a black–white/neutral scheme\n\n**Component Reuse:**\n\t- Prioritize using pre-existing components from src/components/ui when applicable\n\t- Create new components that match the style and conventions of existing components when needed\n\t- Examine existing components to understand the project's component patterns before creating new ones\n\n**IMPORTANT**: Do not use HTML based component like dropdown, calendar, toast etc. You **MUST** always use `/app/frontend/src/components/ui/ ` only as a primary components as these are modern and stylish component\n\n**Best Practices:**\n\t- Use Shadcn/UI as the primary component library for consistency and accessibility\n\t- Import path: ./components/[component-name]\n\n**Export Conventions:**\n\t- Components MUST use named exports (export const ComponentName = ...)\n\t- Pages MUST use default exports (export default function PageName() {...})\n\n**Toasts:**\n  - Use `sonner` for toasts\"\n  - Sonner component are located in `/app/src/components/ui/sonner.tsx`\n\nUse 2–4 color gradients, subtle textures/noise overlays, or CSS-based noise to avoid flat visuals.\n</General UI UX Design Guidelines>"
}
