# RAIN user guide

RAIN screen by screen: what each page is for and what you can do on it,
in the same order as the sidebar. For how RAIN is built, see
[`architecture.md`](architecture.md). For deployment problems, see
[`troubleshooting.md`](troubleshooting.md).

## Contents

- [Signing in](#signing-in)
- [Finding your way around](#finding-your-way-around)
- [Home](#home)
- [Tickets (Records Authority)](#tickets-records-authority)
- [Automation](#automation)
- [Calendar](#calendar)
- [Assets](#assets)
- [Documents](#documents)
- [Client portal](#client-portal)
- [Roles](#roles)
- [Admin](#admin)

## Signing in

Sign in with your email and password. The same form works for local
accounts and LDAP/Active Directory accounts. If SAML is set up, a "Sign
in with SSO" button appears below the form.

If an SMTP relay is configured (Admin > SMTP Relay), local accounts get
a "Forgot password?" link. It emails a reset link that works once, for
one hour. The confirmation message is the same whether or not the
address has an account. Resetting a password signs that account out
everywhere. LDAP and SAML accounts reset their password in the
directory or identity provider instead. Without an SMTP relay, ask an
admin to set your password under Admin > Users.

### First-run setup

A new instance shows a one-time setup wizard instead of the sign-in
page. It asks for:

- The setup token. The app prints it to its startup log
  (`docker compose logs app | grep setup`), or uses `SETUP_TOKEN` from
  `.env` if you set one. Set `SETUP_TOKEN` when more than one web
  replica runs, so every replica accepts the same value.
- The instance name, accent color, and an optional logo (PNG, JPEG,
  SVG, or WebP).
- The first tenant's name and slug. The slug becomes part of the
  tenant's database schema name, so keep it short and lowercase.
- The first internal admin: full name, email, and a password of at
  least 10 characters.

You can change all of these later in Admin. Once the first admin
exists, the setup page redirects to sign-in.

## Finding your way around

Every signed-in page has a sidebar, a top bar, and the page content.

**Sidebar.** Home, Records Authority (tickets), Calendar, Assets,
Documents, and, for admins, Admin. Each expands into a submenu, and
some entries show a live count, such as open incidents. Type in the
"Quick Navigation" box to filter the menu. Drag its edge to resize it.
On narrow screens, the top bar's "Menu" button collapses it to icons.

**Top bar.** From left to right: a breadcrumb with a "?" tip for the
current page, the search bar, a pill showing which tenant you're
working in, and your user menu (name, role, build number, and sign
out).

**Search.** Type a word or phrase to search ticket and document
numbers, titles, descriptions, and document tags. Results are ranked,
with matches highlighted. Type an exact record number (`INC-000001`,
`VULN-000004`, `CHG-000012`, `DOC-000002`, `CI-000001`) to jump
straight to that record. Every ticket and document URL uses its
number.

**Lists.** Every list shows "Showing 1 to 25 of 340" with Previous and
Next. Admins set the page size per tenant (see
[Tenant defaults](#tenant-defaults)).

## Home

The first page after signing in. By default it says "Welcome to
<instance name>". To show something else, open a Markdown or plain-text
document and turn on "Show on landing page" on its Visibility tab. Its
content then appears on Home. If several documents are flagged, they
appear in title order, each with a "Version from <timestamp>" label.

## Tickets (Records Authority)

There are three ticket types, sharing one form, one detail page, and
one export:

| Type | Number | Use it for |
|---|---|---|
| Incident | `INC-000123` | Something is wrong now. |
| Vulnerability | `VULN-000123` | A weakness to fix. |
| Change | `CHG-000123` | Planned work that needs approval. |

The submenu has Events (the live syslog feed), Incidents,
Vulnerabilities, Changes, Kanban, Service Catalog, Custom Fields,
Export, and Import.

### Ticket list

The Incidents, Vulnerabilities, and Changes entries open the same list,
filtered by type. It has:

- A "+ New ticket" button.
- Type pills (All, Incidents, Vulnerabilities, Changes) and a status
  filter.
- Quick filters: Mine, Unassigned, Problematic, and Prioritized (high
  or critical severity).
- A Normal/Condensed switch for row spacing, remembered in your
  browser.
- A table you can sort by number, title, severity, status, or created
  date. Assignee and asset are shown too, and the asset links to its
  page.
- A menu on each row with the same actions as the ticket page, plus
  Mark closed, Mark cancelled (changes only), and Get a hard copy
  (PDF).

Change tickets show an approval-status icon by the title. Problematic
tickets show a repeat icon.

### Kanban board

The same tickets and filters, shown as columns. "Group by" picks the
columns:

- **Status** (default): one column per status. Drag a card to change
  its status.
- **Assignee (workload)**: an "Unassigned" column, then one per person
  who can be assigned. Drag a card to assign it. A group filter shows
  only that group's members, and dragging still assigns to the person.
  A ticket assigned to someone outside the current columns gets its own
  column, which you can drag out of but not into.

If a move fails, the card returns to where it was. The board shows up
to 500 tickets, with a banner when there are more. Narrow the filters
or use the list.

Each card shows the ticket number, icons, severity, title, assignee,
asset, and the same menu as the list.

### New ticket

Open it from "+ New ticket", or by promoting a live event. Fields:

- Type: incident, vulnerability, or change.
- Severity: low, medium, high, or critical.
- Affected asset and assignee (optional, type to search).
- Title (required) and description.
- Any ticket custom fields, at the bottom.

A change also needs a start and end time and an approval flow. The
tenant's default flow is preselected. You can't create a change until
at least one flow exists (Admin > Approval Flows).

When you arrive from an event or from "Promote to Change", the title
and description are filled in and the source is recorded.

### Ticket detail

At the top is a status stepper with one button per status. Click a
status to move the ticket there. Next to it are the quick actions:

- **Promote to Change** (incidents and vulnerabilities).
- **Mark problematic** or **Unmark problematic**.
- **Watch** or **Stop watching**, to get email about comments and status
  changes. The reporter and assignee watch automatically.
- **Escalate**, shown once the tenant has an escalation webhook. It
  calls the webhook for this ticket, shows the response, and posts it
  as a comment. Admins can rename the button.
- **Analyze root cause**. It finds repeat patterns in the ticket's
  events and similar closed tickets. These are hints for a person to
  judge, without a definite cause. You can post the result as a
  comment, copy it, or close it.
- **Export to PDF**.

Below that:

- Severity and title, each editable in place with the pencil icon.
- Badges for problematic, type, and created time.
- The description, read-only. Add context in a comment.
- Details: assignee and asset (editable), who reported it (a person, or
  the policy that created it), the source event (opens the same event
  window as the live feed), what it was promoted from, and the change
  window for changes.
- Linked documents, with "Add link".
- Custom fields, if any, with one Save button.

Editing the title, severity, assignee, or asset of an approved change
asks you to confirm, because it clears the approval.

**Approvals.** Change tickets have an Approval card. It shows the flow,
its overall status, and each step's approver (a group or a person) and
state. If you can decide the current step, you'll see Approve and
Reject, with an optional comment. Otherwise it shows who it's waiting
on. A change with no flow shows a form to attach one.

**Activity.** At the bottom is the full history in one list:
comments, status changes, assignee and asset changes, edits, approval
decisions, document links, escalations, and rule firings. Each entry
shows who or what did it, and when. Add a comment in the box at the
top, and switch between newest and oldest first.

### Events (live feed)

Records Authority > Events shows syslog events as they arrive. A pill
shows the connection state, and Pause freezes the list. You can filter
by text (host, program, or message) and by minimum severity.

CEF, JSON, and key=value messages are detected automatically. They
get a CEF, JSON, or KV badge and a readable one-line summary. Click a
row, or "View full message", to see the whole event: host, program,
severity, full message, parsed fields, and the raw text.

Select one or more events to:

- Turn them into incidents or vulnerabilities.
- Create a new policy from them, with the pattern filled in.
- Discard them.

Events that never become tickets are deleted after the tenant's
retention period.

### Custom fields (tickets)

Records Authority > Custom Fields. None exist by default. A ticket
field applies to every ticket type unless you limit it to one. Ticket
fields can't be required, because policies, the portal, and the
Service Catalog create tickets without filling them in.

"+ New custom field" asks for:

- Key: a lowercase internal name.
- Label: what forms show.
- Field type: Text, Number, Yes/No, Date, URL, Email, or Select.
- Select options, comma-separated (Select only).
- Ticket type: "All types" (default), Incident, Vulnerability, or
  Change.

Custom fields appear on the New ticket form and the ticket page, and
in import and export. To define many at once from a spreadsheet, see
[Import Ticket Field Pack](#tenant-administration).

### Export (tickets)

Records Authority > Export. Filter by type and status, choose CSV,
JSON, or Excel, and set up the columns: include each one or not, set
its header, and set its order. Custom fields appear with the built-in
columns. Save the setup as a profile to reuse it.

Instead of downloading, you can save the export into a document,
optionally shared on the Trust Center. A calendar entry can rerun a
saved export on a schedule.

Choosing JSON shows "JSON transform (optional)". This runs a
[jq](https://jqlang.org/manual/) filter on the rows before export, to
produce a specific format such as OSCAL. Pick a saved filter (a `.jq`
document) or upload a `.jq` file for this export only. If you give
both, the saved one wins. If the filter fails, the page reloads with
the error and nothing downloads.

### Import (tickets)

Records Authority > Import accepts:

- CSV or JSON.
- Nessus `.nessus` files (the XML export).
- OpenVAS/GVM XML exports.
- Amazon Inspector JSON findings. Inspector's CSV export isn't
  supported, because AWS doesn't publish a stable column list for it.

Map columns to Type, Title, Description, Severity, Dedup key, and any
custom fields. Type and title are required. Each row becomes an
incident or a vulnerability. Change rows are rejected, because a change
needs an approval flow. The result screen shows how many tickets were
created, reopened, or left unchanged, with any errors.

Scanner files arrive already mapped. Informational findings are
skipped. If you've imported
[`vulnerability-scan-finding-fields.rain`](compliance-templates/bundles/vulnerability-scan-finding-fields.rain),
scanner details such as check ID and family fill in too, with the same
field names for every scanner.

**Dedup key** makes repeat imports safe. Map it to a value that's
unique per finding (scanner files set it for you). On each import:

- No matching ticket: a new one is created.
- An open match: left alone, except custom field values refresh.
- A closed match: reopened as a regression, marked problematic, with a
  comment naming the import.

Leave it unmapped for a one-time import.

### Service Catalog

Records Authority > Service Catalog, and the portal's Request something
tab. Each service is a short form. Submitting it creates a ticket with
your answers as the description, either JSON or `key=value` lines such
as `username=jdoe`. Change services attach an approval flow
automatically. The ticket page shows which service created it.

Admins define services under
[Tenant Administration](#tenant-administration).

## Automation

Two kinds of rules turn events and ticket activity into action. Both
are under Admin > Tenant Administration.

### Event Promotion Policies

A policy checks each incoming syslog event against a regex pattern on
the message, host, or program. Its promotion type decides what
happens:

- **Single event**: each match becomes a new ticket.
- **Repetition**: the policy builds a title from its template. If an
  open ticket of the same type has that exact title, the event folds
  into it and the ticket is marked problematic. Otherwise a new ticket
  is created. The ticket's Repeats row counts every repeat. The first
  repeat adds a comment, and after that a busy source adds at most one
  summary comment every 15 minutes. "Also flag statistically unusual occurrences"
  (on by default) adds ML anomaly checks, and an unusual event adds a
  note to its ticket.
- **ML anomaly**: a model learns the policy's normal traffic (severity,
  message length, time of day) and creates a ticket for events that
  don't fit. It works best on a broad stream, such as a blank or `.*`
  pattern. For a specific pattern, a Repetition policy with the anomaly
  checkbox usually fits better.

ML anomaly settings:

| Setting | Meaning |
|---|---|
| Algorithm | Half-Space Trees (default, general purpose), Local Outlier Factor (better for values unusual for a time or place, slower), or One-Class SVM (best when normal behavior is steady). |
| Group by | None, host, or program: one model, or one per value. |
| Re-arm cooldown | Minutes before the policy can fire again. |
| Anomaly score threshold | How unusual (0 to 1) an event must be to fire. |
| Warm-up events | Events the model sees before it can fire. |

When enough history exists, an anomaly ticket names the feature that
was furthest from normal and by how many standard deviations.

Single and Repetition policies compete: the first match by Order wins.
Every active ML anomaly policy scores every event.

Every policy has a name, ticket type, severity, match field, pattern
(blank matches everything), order, and title template (`{message}`,
`{host}`, `{program}`, plus `{count}`, `{window}`, and `{score}` for ML).
It can also link an asset by matching host or program against an
asset's External ID. Change policies can attach an approval flow; their
tickets get a 24-hour change window starting now, which you can edit.

Each row has a Test button that checks a sample line without creating
anything. ML policies show their training progress: "No events yet",
"115/250 training", "Live", or a summary by group. The Active checkbox
turns a policy off without deleting it.

### Platform Response Rules

These react after a ticket exists, however it was created, or when a
document needs acknowledgment. Every matching rule fires, and each can
run several actions.

"New rule" asks for a name, trigger, match field (title or
description), pattern, and order. Triggers:

- An incident, vulnerability, or change is created.
- One of those is closed.
- A change is fully approved.
- A document starts needing acknowledgment.

The rule page shows its actions as a flowchart in the order they run.
Click a step to edit or remove it, and use "+ Add action" to add one.
Actions:

- **Notify Slack** or **Notify Email**: send through a notification
  channel. The channel's own type decides how it's delivered.
- **Call a webhook**.
- **Invoke Chat Completions API**: send the ticket to an LLM webhook
  and post the reply as a comment. See the
  [AI triage walkthrough](ai-triage-showcase.md).
- **Attach a document** or **Attach an asset** (as the affected asset).
- **Mark problematic**.
- **Analyze root cause**: post the same analysis as the ticket's button.
  Use it with a "closed" trigger. Pick a Chat Completions webhook to
  have an LLM write a hypothesis from those signals; the signals are
  attached below its reply. If the call fails, the plain analysis is
  posted.
- **Add a watcher**: an email address or a user.

The last six only apply to tickets and are skipped on document rules.
Notifications and webhooks work for both, with `{{doc_number}}`,
`{{title}}`, and `{{description}}` filled in for documents.

Every firing and each action's result is logged on the rule and, for
tickets, in the ticket's activity.

## Calendar

The submenu has Month View, Day View, and New Entry.

**Month view.** A Sunday-to-Saturday grid with Previous and Next, and
.ics import and export. Each day lists its entries and change windows.
Click one to edit it. Recurring entries show a loop icon.

**Day view.** One day's entries and change windows.

**New or edit entry.**

- Title (required), date, and description.
- Repeats: once, daily, weekly, monthly, quarterly, every 6 months, or
  annually, with an optional end date.
- Active (when editing): turn off to hide the entry without deleting
  it.
- "Emit syslog event on occurrence": creates a syslog event (host
  `calendar`) each time, which policies can match. Set "Event program",
  or it defaults to the title.
- Related document: shows the entry on that document's Calendar tab.
  "Also auto-refresh it from its webhook on each occurrence" refreshes
  the document each time, if it has a webhook.

Delete an entry from its edit page.

**Import.** Upload an `.ics` file. RAIN reads `SUMMARY`, `DESCRIPTION`,
`DTSTART`, and `RRULE` (yearly becomes annually, and 3- or 6-month
intervals become quarterly or every 6 months), and ignores the rest.

## Assets

The submenu has All Assets, By Type, Custom Fields, Simple Export,
Export Recipes, and Import.

**Asset list.** A table of name, type, External ID, and status, with a
type filter, Edit and Delete on each row, and "+ New asset".

**New or edit asset.**

- Name (required).
- Asset type. Changing it changes the custom fields below.
- External ID (optional): a serial number, tag, or cloud resource ID.
  Policies match event hosts against it to link assets automatically.
- Status: active, in repair, retired, or decommissioned.
- Custom fields for the type.

When editing, you also get Export to PDF, linked documents, and a list
of linked tickets.

**Custom fields.** Assets > Custom Fields. Each field applies to one
type or all types, and has a key, label, field type, options (Select
only), and a Required setting.

**Asset types.** Admin > Tenant Administration > Asset Types. Each has
a key, name, optional icon, and optional description. Deleting a type
deletes every asset of that type, and the confirmation says so.

**Import.** Pick an asset type, a format (CSV or JSON array), and the
file. Then map each field to a column, or skip it; RAIN suggests
matches from the headers. Rows with a matching External ID update that
asset, and the rest are created.

**Simple Export.** Pick a type (or "All types" for built-in columns
only), set up columns, and choose CSV, JSON, or Excel. You can download
the file or save it into a document, and save the setup as a profile.
JSON exports can use a jq filter, as on the ticket export.

**Export Recipes.** A recipe runs several saved exports and merges the
results into one document, for outputs that need more than one
source, such as an OSCAL System Security Plan. Each step picks a saved
export profile (tickets or assets) and can replace its jq filter.
RAIN collects each step's result under its label. An optional assembly
filter then turns the collection into the final document. See the
[OSCAL SSP walkthrough](oscal-ssp-showcase.md).

## Documents

The submenu has All Documents, Kanban, and New document.

### Document list

A table of number, title, tags, file, and upload date, with a search
box and "+ New document". Icons by the number show a document's flags:

| Icon | Meaning |
|---|---|
| Home | Shown on Home. |
| Refresh | Filled from a webhook. The tooltip says whether it refreshes on view. |
| Calendar | Linked to a calendar entry. |
| Shield | Shared on the portal's Trust Center tab. |
| Warning | Past its review date. |

Filter by tag with the dropdown or by clicking a tag. "Overdue for
review" shows only documents past their review date. Documents with no
review date never count as overdue.

### Documents Kanban board

The same documents as columns. "Group by" picks them:

- **Tag** (default): one column per tag, ignoring case, plus
  "Uncategorized". A document with several tags appears in each of
  those columns. Dragging a card to another tag swaps that one tag and
  keeps the others. Dropping it on Uncategorized removes the tag.
- **Owner**: a "No owner" column, then one per person, optionally
  limited to a group. Drag to reassign.

Each mode can also filter by the other: by person in tag mode, by tag
in owner mode. If a move fails, the card goes back and an error shows.

### New document

Two cards at the top choose how to start:

- **Upload a file**, up to 25 MB.
- **Type new content**, as `.txt`, `.md`, or `.jq` (a saved export
  filter).

Title is required. Description and tags (comma-separated) are optional.
Starting from another record's "Attach document" links the new
document to it.

### Document detail

The header has Download, Export to PDF, and Delete. The tabs:

- **Basics**: tags, description, and upload date.
- **Ownership**: the owner (separate from who uploaded it) and an
  optional review date.
- **Acknowledgment**: an "I have read this" button and a log of who
  read it, and when. "Requires acknowledgment from" (a group or person)
  makes it mandatory: those people get an email and see it under
  Pending actions in the portal until they acknowledge. Requesting
  again asks everyone, including people who already acknowledged.
- **Visibility**: "Shareable in the client portal" publishes it on the
  portal's Trust Center tab for every visitor, including anonymous
  ones. "Show on landing page" puts it on Home. "Pin to portal" shows
  its content on the portal's front page. All three are off by default
  and independent.
- **Contents** (`.txt` and `.md`): an editor, with a Write/Preview
  switch for Markdown and a "Last updated" time. Saving with no real
  change records nothing.
- **Auto-update** (`.txt` and `.md`): pick a webhook to fill the
  content.
  - "Emit syslog alert on change" raises an event with a short diff
    whenever the content changes, from a refresh or an edit.
  - "Refresh when rendering" calls the webhook each time this page or
    Home shows the document. If the call fails, the last saved version
    is shown, with a notice on this page.
  - "Refresh from webhook" refreshes it now and shows when it last ran.
- **Links**: linked tickets and assets, with Unlink and a search box to
  add more.
- **Calendar**: entries tied to this document, with Edit, Delete, and
  "+ New reminder".

## Client portal

The portal is at `/portal/<tenant-slug>`, with no sidebar. It opens
with a greeting, then a row of summary tiles, then the tabs, shown as
large tiles with a one-line hint. Every visitor sees:

- **Today's events**: calendar entries and change windows for today, up
  to five, with "+N more".
- **Request something** (the default tab): the Service Catalog.
- **Report a problem**: the incident report form.

Both forms work without signing in unless the tenant requires sign-in.
Anonymous reports record "an unauthenticated user" as the reporter.

Signed-in visitors also get:

- A search bar under the greeting.
- "Tickets reported by me" on the Report a problem tab, with Escalate
  buttons when the tenant has an escalation webhook. Click a ticket
  number to see its timeline, with a link to the full ticket.
- **Pending actions**: changes waiting for your approval and documents
  waiting for your acknowledgment, which you can acknowledge right
  there.
- **Document archive**: every document in the repository.
- Summary tiles with your open tickets and the items waiting on you,
  next to Today's events.

**Trust Center.** Once a document is marked shareable, a tab lists
every shareable document for anyone, even when the tenant requires
sign-in. In that case anonymous visitors see only this tab. The tab is
called "Shareable documents" by default; most tenants rename it.

A signed-in user from a different tenant always gets a "not permitted"
page.

**Portal settings** are under Admin > Branding > "Public incident
portal" (Incident Portal in a client admin's menu). An internal admin
switches to the tenant first.

| Setting | Effect |
|---|---|
| Require sign-in | On: only the tenant's signed-in users can submit. Off: anyone with the link can. The Trust Center is public either way. |
| Show instance branding | On: the instance's logo, name, and color. Off: a plain page with the tenant name only. |
| Escalation webhook | The webhook every Escalate button calls. Unset: no Escalate button. |
| Escalation button label | Default "Escalate". For example, "Page On-Call". |
| Shareable documents tab name | Default "Shareable documents". |

### Tenant defaults

Also under Admin > Branding:

- **Record list page size**: 10, 25 (default), 50, 100, or 200. Applies
  to the tenant's tickets, assets, documents, and admin lists.
  Platform lists (tenants, users, syslog sources) aren't affected.
- **Custom JS for the main app** and **for the client portal**: HTML or
  script added to the end of every page, for analytics or a chat
  widget. Both are blank by default and are added to pages exactly as
  typed. Only an internal admin can change them. The app snippet never
  runs for internal admins, so tenant scripts can't act with platform
  rights.

## Roles

Assign roles under Admin > Users.

| Role | Can |
|---|---|
| Internal Admin | Manage the whole platform and every tenant, and switch between tenants. Doesn't belong to a tenant. |
| Client Admin | Administer one tenant (Tenant Administration). |
| Client | Use one tenant, with no admin screens. |

Client and Client Admin accounts must have a tenant.

## Admin

Admin is visible to internal and client admins, in two sections.

### Platform Administration

Internal admins only. Settings for the whole instance.

**Branding.** Instance name, accent color, font (from a list of system
and web-safe fonts, nothing loaded from a CDN), look, and logo (up to
5 MB; leave the field empty to keep the current one). Changes apply to
every tenant at once. There are three looks:

- **Clean look** (the default): a white sidebar, soft rounded cards,
  pill buttons, and gentle accent-tinted shadows.
- **Classic look**: the original dark sidebar and palette with pill
  buttons.
- **Straight lines**: the original dark sidebar and palette with square
  corners throughout.

An instance that saved a button style before looks existed keeps its
appearance: square becomes Straight lines and rounded becomes the
Classic look.

**Tenants.** A table of tenants, each with an Active switch and a
"Switch to" button, plus "+ New tenant" (name and slug). Turning a
tenant off blocks it at once, even for people in the middle of a
session: clients see a "contact your administrator" page, and internal
admins return to this list. Admin > Users marks affected clients.

**Auth Providers.** Local (always on), LDAP, and SAML, each with its
status and last sync.

- **LDAP**: one directory, synced into one tenant. Settings cover the
  connection (server URI, StartTLS, bind DN and password), user sync
  (base DN, filter, email and name attributes), group sync (base DN,
  filter, name and member attributes), the target tenant, and the sync
  interval. "Test connection" and "Sync now" are on the status card.
  Synced users sign in against the directory.
- **SAML**: one identity provider, for one tenant. The page shows this
  instance's metadata and ACS URLs. Settings cover the IdP (entity ID,
  SSO URL, signing certificate), this instance's entity ID, attribute
  mapping (username, email, name, role), and which role value grants
  Internal Admin (case-sensitive; any other value grants Client). A
  first sign-in creates the user. An email that already belongs to a
  local or LDAP account is refused. Every sign-in updates the name and
  role from the IdP.

**SMTP Relay.** One relay for the instance: host, port, from address,
username, password (leave blank to keep it), and STARTTLS. Recipients
are set per tenant in notification channels.

**Syslog Listener.** Shows the listener's status and ports, and sets
how long unpromoted events are kept (in hours: minimum 0.5, default
12). The routing table sends incoming events to a tenant, or discards
them, by host or program pattern. Each rule has an action, tenant,
match field, pattern, optional regex switch, and order. The first match
wins, and events that match nothing are dropped. Syslog over TLS is
turned on in the deployment settings; see
[architecture](architecture.md#event-intake).

**Users.** Every user across tenants: name, email, role, tenant, sign-in
source, active state, and last login. "+ New user" asks for full name,
email, password, role, and tenant (required for clients and client
admins). Edit a user to change their name, role, or tenant, reset a
local password, or deactivate them. LDAP users show their directory DN
instead of a password; sync updates their name, tenant, and active
state, but leaves the role alone. Export CSV with the last-login column
to review dormant accounts.

**API Documentation.** Swagger docs for every route in the app, grouped
by area. These are the same routes the UI uses. To connect other
systems, use webhooks and Platform Response Rules.

**Config Bundles.** Export or import the instance settings as one
`.rain` file: instance name, colors, font, logo, portal background,
SMTP relay, LDAP and SAML settings, and syslog routing rules. "Include
secrets" (off by default) adds the SMTP and LDAP passwords in readable
form. Import updates existing settings by name. Rules or providers that
point at a tenant slug that doesn't exist are skipped or imported
turned off, as the result explains. The tenant card on the same page is
separate.

### Tenant Administration

Internal admins (for the tenant they've switched to) and client admins
(for their own tenant).

**Groups.** Named sets of users, used for approval steps and required
acknowledgments. The list shows name, description, member count, and
source (local or LDAP). On a group's page you can add and remove
members. LDAP groups are overwritten on every sync.

**Ticket Statuses.** The tenant's statuses, each with an order, label,
key, color, "counts as closed" (which records a closed date), and
Active. Deactivating or deleting a status leaves tickets already in it
unchanged.

**Notification Channels.** Destinations for rule notifications: email
(comma-separated recipients), Slack (incoming webhook URL), or an
existing webhook. Email and Slack channels have an editable message,
and email has a subject. Both accept `{{ticket_number}}`, `{{title}}`,
`{{description}}`, `{{severity}}`, `{{status}}`, and `{{ticket_type}}`.

**Approval Flows.** Ordered approval steps for changes. Each flow has a
name, an optional default flag, "Emit syslog on full approval" (off by
default), and any number of steps. Each step has a label and either a
group or a person; if both are set, the group wins. A step opens only
when the one before it is approved.

**Event Promotion Policies** and **Platform Response Rules.** See
[Automation](#automation).

**Webhooks.** Outbound calls used by rules, document auto-update,
notification channels, and Escalate. Each has a name, method, URL,
timeout, success codes (comma-separated), headers (one `Name: value`
per line), a JSON payload template (ignored for GET) with the same
double-brace placeholders as notification channels, and "Emit syslog
alert on failure" (off by default). A Chat Completions webhook also has
a model, a system prompt, and an optional context document. Calls to
loopback and link-local addresses, such as cloud metadata endpoints,
are always blocked.

**Placeholders.** There are two placeholder styles. A placeholder in
the wrong style stays as literal text.

| Style | Where | Values |
|---|---|---|
| Double braces, `{{title}}` | Webhook payloads, notification messages and subjects | `{{ticket_number}}`, `{{ticket_type}}`, `{{title}}`, `{{description}}`, `{{severity}}`, `{{status}}`. Document refresh calls fill none of these, so keep those payloads static. |
| Single braces, `{message}` | Event Promotion Policy title templates | `{message}`, `{host}`, `{program}`, plus `{count}`, `{window}`, `{score}` for ML anomaly. |

**Asset Types.** See [Assets](#assets).

**Service Catalog.** The tenant's request forms. "+ New service" asks
for:

- Name, key (used in the URL), description, and Active.
- An icon for the service's tile. "Default" uses the ticket type's
  icon.
- What it produces (ticket type), its severity, and the answer format
  (JSON or `key=value`).
- For changes, the approval flow (required).
- Up to 10 questions, each with a key, text, type (Text, Number,
  Yes/No, Date, URL, Email, or Select), options for Select, and
  Required.
- Optionally, a source document per question. The question then takes
  its options or default from the document: its whole content (one
  option per line), regex matches, or JSONPath results. Select
  questions get every match as an option; other types get the first as
  a default. Preview shows what a source resolves to.

**Import Ticket Field Pack.** Defines many ticket custom fields at once
from a CSV or Excel file with a header row. Data rows help RAIN guess
each field's type; with headers only, everything starts as Text. Review
and edit each field's key, label, and type, and choose which to
include. Fields whose key already exists start unchecked.

**Config Bundles.** Export or import this tenant's configuration as a
`.rain` file: asset types, custom fields, ticket statuses, groups, local
users, notification channels, webhooks, approval flows, policies,
rules, Service Catalog items, export profiles, and export recipes.
References between them use names, so a bundle works on another tenant
or instance. References to specific documents or assets are dropped and
listed in the result. "Include secrets" carries channel settings,
webhook headers, and password hashes; without it, imported users have
no password. Import updates matching items by name or key, and never
overwrites an existing user.

The starter templates in
[`compliance-templates/bundles/`](compliance-templates/bundles/) import
here. Each one sets up a ready-to-use register or field set. See the
[compliance templates guide](compliance-templates/README.md).
