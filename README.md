# The Innovative Solutions | AI Department

Local pilot. Install Python and run "python -m pip install -r requirements.txt" followed by "python app.py". Open http://127.0.0.1:5178 on this computer. The first account is the administrator. Set it up before any shared use. Keep private/ out of source control. Back up this folder with the app stopped.

1. TIS is the Super Admin. Under Team set up Vinayak for CCTV and Neha for Chatbot / Calling CRM. Add interns directly under their lead. Share initial passwords privately. Each person can change their password under Team.
2. Create a project for either department. Pick an owner and check the other team members. Edit starter modules to assign work. A project reaches 100% when all its modules are Done.
3. Each assigned member can post or revise a written standup for each project on the current Indian calendar date. Leads can review previous dates. Standup notes do not overwrite module status.
4. Use project documentation links for access-controlled HTTPS resources. File permissions are controlled by the linked service. Never paste API keys, credentials or personal data.
5. Use Reports to print or save a PDF. The report shows current module status, due dates and standup blockers. Intern views are project-scoped. Team lists names and roles across the department.
6. The Super Admin manages both teams. Each lead manages only their own department. Management has read-only project access. Interns can update owned modules and add links on assigned projects.

This build is for local evaluation. It has no live attendance integration, video calling or email. Before team rollout, review permissions, add account recovery, login throttling and audit trails, use a production WSGI service behind HTTPS with TIS_HTTPS=1 and protected backups. Do not expose the development server. Run python check.py for an isolated workflow test.


Interns use the same login, then My work, Daily standup and My profile. General standups are available without project assignment. Project notes are visible to project members. Interns cannot open management reports.
Use Task board to switch list and board views, filter tasks, edit deadlines and review updates. Interns submit work for review. Only leads and the Super Admin can mark work Done. Standup history measures submissions, not attendance.
