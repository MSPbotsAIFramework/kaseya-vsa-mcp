"""What each changing generated tool does in Kaseya VSA and whether it can be undone (shown in the tool description).

VSA has no undo call. "Undo" below means doing the opposite change by hand with the other tools or in the VSA console.
"""
_P = "kaseya_vsa_gen_"

_SHORT = {
    # agents and assets
    "delete_asset": "Deletes that one asset record from VSA. It cannot be undone; the record would have to be created again.",
    "delete_agent": "Deletes that one agent from VSA, with all its audit and log data; uninstall_first=true waits for the agent to uninstall on the machine first. It cannot be undone; the machine must be installed again.",
    "rename_agent": "Renames that one agent in VSA. Undo by renaming it back; the old name is not kept.",
    "update_checkin_control": "Replaces the check-in control settings of that one agent (the K-Server it reports to and the check-in time). A wrong server address makes the agent unable to reach VSA. Undo by sending the old values, which are not kept; read them first.",
    "update_user_profile": "Replaces the user profile settings of that one agent (contact details, notes, tool tip, auto assign). Undo by sending the old values, which are not kept.",
    "update_temp_directory": "Changes the temp directory the agent uses on its machine. Undo by sending the old path, which is not kept.",
    "add_live_connect_audit_log_entry": "Adds one entry to the Live Connect audit log of that agent. Log entries cannot be removed.",
    "update_purchase_and_warranty_expiration_dates": "Sets the purchase date and warranty expiry date of that one agent. Undo by sending the old dates, which are not kept.",
    "add_note_to_agent": "Adds one note to that agent for the signed-in user. Remove it with the agent note delete tool.",
    "update_agent_note": "Rewrites the text of the agent notes named in the body. The old text is not kept.",
    "delete_agent_note": "Deletes that one agent note. It cannot be undone.",
    # audits, procedures, patches (these start work on managed machines)
    "run_baseline_audit": "Starts a baseline audit on that agent machine now; it replaces the stored baseline audit once finished. It cannot be stopped from here.",
    "schedule_baseline_audit": "Schedules a baseline audit on that agent; replaces its existing baseline audit schedule. Undo by scheduling again with the old settings.",
    "run_latest_audit": "Starts a latest audit on that agent machine now. It cannot be stopped from here.",
    "schedule_latest_audit": "Schedules a latest audit on that agent; replaces its existing latest audit schedule.",
    "run_sysinfo_audit": "Starts a sysinfo audit on that agent machine now. It cannot be stopped from here.",
    "schedule_sysinfo_audit": "Schedules a sysinfo audit on that agent; replaces its existing sysinfo audit schedule.",
    "run_agent_procedure": "Runs that agent procedure on that agent machine now. What it does depends on the procedure (it can run scripts, restart or change the machine) and it cannot be undone or stopped from here. Only run it when asked for that procedure and machine.",
    "schedule_agent_procedure": "Schedules that agent procedure to run on that agent machine; what it does depends on the procedure. Undo by cancelling the schedule (the cancel scheduled agent procedure tool).",
    "cancel_scheduled_agent_procedure": "Cancels the scheduled run of that agent procedure on that agent. Undo by scheduling it again.",
    "run_patch_scan": "Starts a missing-patch scan on that agent machine now. It changes no patches.",
    "schedule_patch_scan": "Schedules a missing-patch scan on that agent machine. Undo by cancelling the scheduled patch.",
    "set_patch_ignore": "Sets Ignore for the listed patches on that agent, so they are no longer installed. Undo with the remove patch ignore tool.",
    "remove_patch_ignore": "Removes the Ignore setting for that patch on that agent, so VSA can install it again.",
    "run_patch_update": "Installs the patches named in the body on the machines named in the body now; machines may restart. It cannot be undone from here.",
    "delete_patch": "Deletes a patch with the given query settings from VSA patch management. It cannot be undone.",
    "cancel_scheduled_patch": "Cancels the scheduled patch run for that agent machine. Undo by scheduling it again.",
    # quick launch and settings
    "delete_quick_launch_agent_procedure": "Removes that agent procedure from the Quick Launch list of the signed-in user; the procedure itself stays. Undo by adding it back (the update quick launch tool).",
    "update_quick_launch_agent_procedure": "Adds or changes that procedure in the Quick Launch list of the signed-in user. Undo with the delete quick launch tool.",
    "set_ask_before_running_setting": "Sets the 'Ask before executing' checkbox of Quick View for the signed-in user. Undo by sending the old value.",
    # documents, files
    "delete_document": "Deletes that one document or folder from the Audit > Documents page of that agent. It cannot be undone.",
    "update_document_folder": "Adds a folder on the Audit > Documents page of that agent. Undo by deleting the folder.",
    "move_document": "Moves one document to another folder on the Audit > Documents page of that agent. Undo by moving it back.",
    "rename_document": "Renames one document on the Audit > Documents page of that agent (source to destination). Undo by renaming it back.",
    "delete_get_file": "Deletes that one file from the Get File page of that agent. It cannot be undone.",
    "add_custom_extension_folder": "Adds a folder in the custom extension repository of that agent. Undo by deleting the folder.",
    "delete_custom_extensions_folder": "Deletes that folder in the custom extension repository of that agent, with everything in it. It cannot be undone.",
    # organizations and people
    "add_organization": "Creates one organization in VSA. Undo by deleting it, if nothing was added under it.",
    "update_organization": "Updates that organization; fields not in the body may be cleared by VSA. The old values are not kept; read them first.",
    "delete_organization": "Deletes that one organization. It cannot be undone.",
    "add_department": "Creates one department in that organization. Undo by deleting it.",
    "update_department": "Updates that department. The old values are not kept; read them first.",
    "delete_department": "Deletes that one department. It cannot be undone.",
    "add_machine_group": "Creates one machine group in that organization. Undo by deleting it.",
    "update_machine_group": "Updates that machine group. The old values are not kept; read them first.",
    "delete_machine_group": "Deletes that one machine group. It cannot be undone.",
    "add_staff": "Creates one staff record in that department. Undo by deleting it.",
    "update_staff": "Updates that staff record. The old values are not kept; read them first.",
    "delete_staff": "Deletes that one staff record. It cannot be undone.",
    # users, roles, scopes
    "add_user": "Creates one VSA user account with the password in the body. Undo by deleting or disabling the user.",
    "update_user": "Updates that VSA user account (name, roles, scopes, and the password if given). The old values are not kept; read them first.",
    "delete_user": "Deletes that one VSA user account. It cannot be undone.",
    "disable_user": "Disables that user account, so the user can no longer sign in. Undo with the enable user tool.",
    "enable_user": "Enables that user account again. Undo with the disable user tool.",
    "add_user_role": "Creates one user role. Undo by deleting it.",
    "delete_role": "Deletes that one user role. It cannot be undone.",
    "add_user_to_user_role": "Adds that user to that role, which gives the user the role's rights. Undo in the VSA console; this server has no call to remove a member.",
    "add_scope": "Creates one scope. Undo by deleting it.",
    "delete_scope": "Deletes that one scope. It cannot be undone.",
    "add_machine_group_to_scope": "Adds that machine group to that scope, so its users see the machines. Undo in the VSA console; this server has no call to remove it.",
    "add_organization_to_scope": "Adds that organization to that scope, so its users see its machines. Undo in the VSA console; this server has no call to remove it.",
    "add_user_to_scope": "Adds that user to that scope, so the user sees its machines. Undo in the VSA console; this server has no call to remove it.",
    "delete_session": "Ends the current VSA session of the signed-in user (a logout). The next call signs in again by itself.",
    # tenants and licensing
    "add_tenant": "Creates a tenant partition with modules, role types and license limits. A tenant can be deactivated or deleted, but may count against the license.",
    "rename_tenant": "Renames the tenant partition. Undo by renaming it back.",
    "delete_tenant": "Removes that tenant partition and its data. It cannot be undone.",
    "deactivate_tenant": "Deactivates that tenant partition (its users cannot sign in); its data is kept. Undo by activating it in the VSA console.",
    "activate_modules_for_tenant": "Activates the listed modules for that tenant, which can use up licenses.",
    "set_tenant_license_limit": "Changes a license limit of that tenant. Undo by sending the old limit, which is not kept.",
    "activate_roletype_for_tenant": "Activates the listed role types for that tenant.",
    "set_roletype_limit_for_tenant": "Sets how many users a role type can have in that tenant. Undo by sending the old limit, which is not kept.",
    "set_module_usage_type": "Sets the usage type of a module in that tenant, which turns a specialised feature on. Undo by sending the old usage type, which is not kept.",
    "add_roletype": "Creates a role type with its function list. Undo by deleting it.",
    "delete_roletype": "Removes that role type from the entire VSA. It cannot be undone.",
    "enable_disable_third_party_apps": "Enables or disables third party apps for that tenant (enable true or false). Undo by sending the opposite value.",
    # agent install
    "create_agent_install_link_for_machine_group": "Creates an agent install package link for a machine group; anyone with the link can install an agent into it. Nothing existing changes.",
    "add_agent_install_packages": "Adds an agent install package record. Undo by deleting the package.",
    "delete_agent_install_package": "Deletes that agent install package. It cannot be undone.",
    # custom fields
    "add_agent_custom_field": "Adds an agent custom field to VSA. Undo by deleting the field.",
    "update_agent_custom_field_name": "Renames an agent custom field for every agent. Undo by renaming it back.",
    "update_agent_custom_field_value": "Sets the value of that custom field on that agent. The old value is not kept.",
    "delete_agent_custom_field": "Deletes that agent custom field and its values on every agent. It cannot be undone.",
    # tickets, alarms, messages
    "add_service_desk_ticket_note": "Adds one note to that service desk ticket; the Hidden flag decides whether the customer sees it. Notes cannot be removed here.",
    "update_service_desk_custom_field": "Sets the value of a custom field of that service desk ticket. The old value is not kept.",
    "update_service_desk_ticket_priority": "Changes the priority of that service desk ticket. Undo by setting the old priority.",
    "update_service_desk_ticket_status": "Changes the status of that service desk ticket (it can close it and trigger its rules). Undo by setting the old status.",
    "assign_staff_to_ticket": "Assigns that staff member to that service desk ticket, which can notify them. Undo by assigning someone else.",
    "add_ticketing_ticket": "Creates one ticket in Ticketing; it can send notifications. Undo by closing it in VSA.",
    "add_ticketing_ticket_note": "Adds a note to that Ticketing ticket; it can send notifications. Notes cannot be removed here.",
    "close_alarm": "Closes that alarm with the note given in the body. Undo is not possible from here; the alarm may be raised again by the monitor.",
    "send_email": "Sends one real email from VSA to the address in the body. It cannot be recalled.",
    "add_notification": "Creates one notification that VSA shows to its users. Undo by deleting it in the VSA console.",
    "add_third_party_notification": "Adds one notification shown to admins of that tenant when they sign in. Undo with the delete third party notification tool.",
    "delete_third_party_app_notification": "Deletes that one third party app notification. It cannot be undone.",
    "set_message_as_read": "Sets the IsRead flag of the Info Center messages listed in the body to the given value. Undo by sending the opposite value.",
    "delete_message": "Deletes that one Info Center message. It cannot be undone.",
    # admin tasks and session timers
    "create_admin_tasks": "Creates one admin task type. Undo in the VSA console.",
    "create_sessions_timer": "Creates one session timer (a running time clock) in VSA; it is not committed to a work order until committed. Undo by deleting it.",
    "update_session_timer": "Updates the data of that session timer; it is not committed to a work order. The old data is not kept.",
    "remove_session_timer": "Commits that session timer to VSA as time entry and removes the timer. It cannot be undone from here.",
    "delete_session_timer": "Deletes that session timer without committing its time. It cannot be undone.",
}

EFFECTS = {_P + k: v for k, v in _SHORT.items()}

# A change is sent once and the client reports a bare 204 as {"no_content": true}, so an empty 200 confirms nothing.
WRITE_KWARGS = {"strict_write": True}
EMPTY_WRITE_UNKNOWN = True

# Tools that return a credential or install link in plain text are served as gated tools; see SECRET_TOOLS.
NEVER_SERVED = frozenset()

PAGING_PARAMS = (("top", "skip"),)
SECRET_TOOLS = ("kaseya_vsa_gen_get_credentials", "kaseya_vsa_gen_create_agent_install_link_for_machine_group")
