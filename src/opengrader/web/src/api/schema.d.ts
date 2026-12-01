// Generated from FastAPI. Run npm run generate:api to update.
export interface paths {
    "/auth/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Auth Status */
        get: operations["auth_status_auth_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/logout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Logout */
        post: operations["logout_auth_logout_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/staff": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Staff */
        get: operations["staff_api_staff_get"];
        put?: never;
        /** Add Staff */
        post: operations["add_staff_api_staff_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/staff/role": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Change Staff Role */
        put: operations["change_staff_role_api_staff_role_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/staff/remove": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Remove Staff */
        post: operations["remove_staff_api_staff_remove_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/workspace": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Workspace */
        get: operations["get_workspace_api_workspace_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/folder-session/sync": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sync Folder Session */
        post: operations["sync_folder_session_api_folder_session_sync_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/folder-session/convert": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Convert Folder Session */
        post: operations["convert_folder_session_api_folder_session_convert_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Assignments */
        get: operations["assignments_api_assignments_get"];
        put?: never;
        /** Create Assignment */
        post: operations["create_assignment_api_assignments_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignment-summaries": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Assignment Summaries */
        get: operations["assignment_summaries_api_assignment_summaries_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/imports": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Import Submissions */
        post: operations["import_submissions_api_assignments__assignment_id__imports_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/drafts/preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Preview */
        post: operations["preview_api_drafts_preview_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/drafts/edit": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Edit Preview */
        post: operations["edit_preview_api_drafts_edit_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/drafts/pdf": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Preview Pdf */
        post: operations["preview_pdf_api_drafts_pdf_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Update Assignment */
        put: operations["update_assignment_api_assignments__assignment_id__put"];
        post?: never;
        /** Delete Assignment */
        delete: operations["delete_assignment_api_assignments__assignment_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/questions/{question_id}/rubric": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Save Rubric */
        put: operations["save_rubric_api_assignments__assignment_id__questions__question_id__rubric_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/answer-fields": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Answer Fields Of
         * @description Every question (or part) of the answer key that takes an answer.
         *
         *     A draft keeps a multiple-choice question's options as lines of its
         *     text; they are listed here as choices, which is what saving a correct
         *     one makes them.
         */
        get: operations["answer_fields_of_api_assignments__assignment_id__answer_fields_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/answers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Save Answers
         * @description Add or change the answers of several questions; a folder session only.
         *
         *     One write into the answer key file (`folder_session.edit_answer_key`),
         *     so either every answer here is saved or none is. No grade changes:
         *     what was graded stays graded until auto-grading is run again.
         */
        put: operations["save_answers_api_assignments__assignment_id__answers_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/regrade": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Regrade
         * @description Grade the folder's work again with its answer key; a folder session only.
         *
         *     The rule-based part of auto-grading, run on the files and then
         *     brought back here (`folder_session.regrade_folder`). No AI is used
         *     from the browser. A workspace has no files to grade in place.
         */
        post: operations["regrade_api_assignments__assignment_id__regrade_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/source": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Source */
        get: operations["source_api_assignments__assignment_id__source_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/qa": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Qa */
        get: operations["qa_api_assignments__assignment_id__qa_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/pdf": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Pdf */
        get: operations["pdf_api_assignments__assignment_id__pdf_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/submissions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Submissions */
        get: operations["submissions_api_assignments__assignment_id__submissions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/statistics": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Statistics */
        get: operations["statistics_api_assignments__assignment_id__statistics_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/submissions/{submission_id}/questions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Questions */
        get: operations["questions_api_assignments__assignment_id__submissions__submission_id__questions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/submissions/{submission_id}/answers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Answers */
        get: operations["answers_api_assignments__assignment_id__submissions__submission_id__answers_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/submissions/{submission_id}/document": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Document */
        get: operations["document_api_assignments__assignment_id__submissions__submission_id__document_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/submissions/{submission_id}/answers/{question_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Answer */
        get: operations["answer_api_assignments__assignment_id__submissions__submission_id__answers__question_id__get"];
        /** Save */
        put: operations["save_api_assignments__assignment_id__submissions__submission_id__answers__question_id__put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Me
         * @description Who this caller is here: the owner, or an account that joined.
         */
        get: operations["me_api_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/sharing": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Sharing */
        get: operations["get_sharing_api_sharing_get"];
        /**
         * Put Sharing
         * @description Share with a group of accounts on this computer, or stop; set who
         *     is an instructor. Only the owner: it decides who may write here.
         */
        put: operations["put_sharing_api_sharing_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/change-requests": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Change Requests */
        get: operations["list_change_requests_api_assignments__assignment_id__change_requests_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/change-requests/{request_id}/{decision}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Decide Change Request */
        post: operations["decide_change_request_api_assignments__assignment_id__change_requests__request_id___decision__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/agent-grades": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Save Agent Grades
         * @description An AI assistant's copy merged back (`core/agent/workspace.py`).
         *
         *     The assistant is a grader account of its own here (`merge.actor`),
         *     under the same rule a grader who joined from another account has:
         *     it may grade an answer nobody has graded, or one it graded last; a
         *     grade anyone else gave becomes a change request the owner approves
         *     or dismisses (`Q`). Each grade goes through `save_grade`, so it is
         *     checked against the current rubric, scored and recorded like any
         *     other. Only the owner sends a copy home: it made the copy.
         */
        post: operations["save_agent_grades_api_assignments__assignment_id__agent_grades_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/answer-key": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Replace Assignment Key
         * @description Store a whole answer key while grading is under way (owner only).
         *
         *     Before any submission this is the Answer key page's own save. After,
         *     it is `answer_key.replace_answer_key(strict=True)`: the questions must
         *     stay the same, a renamed or re-pointed rubric is carried into the
         *     grades and re-scored, and a key that would drop a rubric option a
         *     saved grade uses is refused whole (422). Used for fixes an AI
         *     assistant suggested and the teacher accepted; whether the
         *     assignment's qa.md file follows is the caller's business, because
         *     write-back never carries the key to files.
         */
        put: operations["replace_assignment_key_api_assignments__assignment_id__answer_key_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/assistant": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Assistant Overview
         * @description What the assignment is ready for, and the copies and key folders made so far.
         */
        get: operations["assistant_overview_api_assignments__assignment_id__assistant_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/assistant/copies": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Make Copy
         * @description A redacted copy for the assistant (every answer image is read for
         *     the student's name first, so this takes a moment).
         */
        post: operations["make_copy_api_assignments__assignment_id__assistant_copies_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/assistant/copies/{name}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Copy */
        delete: operations["delete_copy_api_assignments__assignment_id__assistant_copies__name__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/assistant/copies/{name}/merge": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Preview Merge
         * @description What merging the copy back would do; nothing is written.
         */
        get: operations["preview_merge_api_assignments__assignment_id__assistant_copies__name__merge_get"];
        put?: never;
        /**
         * Merge Copy
         * @description Merge it back: AI grades where nobody graded, change requests elsewhere.
         */
        post: operations["merge_copy_api_assignments__assignment_id__assistant_copies__name__merge_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/assistant/copies/{name}/suggestions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Copy Suggestions */
        get: operations["copy_suggestions_api_assignments__assignment_id__assistant_copies__name__suggestions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/assistant/copies/{name}/suggestions/{suggestion_id}/accept": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Accept Fix
         * @description Store the fix in the workspace's key, and in qa.md when `key_file` says so.
         */
        post: operations["accept_fix_api_assignments__assignment_id__assistant_copies__name__suggestions__suggestion_id__accept_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/assistant/copies/{name}/suggestions/{suggestion_id}/dismiss": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Dismiss Fix */
        post: operations["dismiss_fix_api_assignments__assignment_id__assistant_copies__name__suggestions__suggestion_id__dismiss_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/assistant/key-folders": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Make Key Folder
         * @description A folder beside the workspace with the assignment's key and no student work.
         */
        post: operations["make_key_folder_api_assignments__assignment_id__assistant_key_folders_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/assistant/key-folders/use": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Use Key Folder
         * @description Store the key the assistant wrote, checked first.
         */
        post: operations["use_key_folder_api_assignments__assignment_id__assistant_key_folders_use_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/submissions/replace": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Replace Submissions
         * @description After two pieces of one paper were joined and read again in the
         *     class folder: drop both and publish the joined file afresh. Their
         *     grades go with them — the client carries the ones still valid over
         *     to the new submission, through the ordinary save.
         */
        post: operations["replace_submissions_api_assignments__assignment_id__submissions_replace_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assets/{name}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Asset */
        get: operations["asset_api_assets__name__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/jobs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Job Status */
        get: operations["job_status_api_jobs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/submissions/{submission_id}/feedback": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Feedback */
        get: operations["feedback_api_assignments__assignment_id__submissions__submission_id__feedback_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/feedback": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Feedback Archive */
        get: operations["feedback_archive_api_assignments__assignment_id__feedback_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/jobs/{assignment_id}/{submission_id}/retry": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Retry */
        post: operations["retry_api_jobs__assignment_id___submission_id__retry_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Events */
        get: operations["events_api_events_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/scans": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Scans */
        get: operations["list_scans_api_assignments__assignment_id__scans_get"];
        put?: never;
        /** Upload Scan */
        post: operations["upload_scan_api_assignments__assignment_id__scans_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/scans/{batch_id}/analyze": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Analyze Scan */
        post: operations["analyze_scan_api_assignments__assignment_id__scans__batch_id__analyze_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/scans/{batch_id}/groups": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Review Scan */
        put: operations["review_scan_api_assignments__assignment_id__scans__batch_id__groups_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/scans/{batch_id}/process": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Process Scan */
        post: operations["process_scan_api_assignments__assignment_id__scans__batch_id__process_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/scans/{batch_id}/pdf": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Scan Pdf */
        get: operations["scan_pdf_api_assignments__assignment_id__scans__batch_id__pdf_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/scans/{batch_id}/remove": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Remove Scan */
        post: operations["remove_scan_api_assignments__assignment_id__scans__batch_id__remove_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/scans/{batch_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Scan */
        delete: operations["delete_scan_api_assignments__assignment_id__scans__batch_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/scans/{batch_id}/restore": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Restore Scan */
        post: operations["restore_scan_api_assignments__assignment_id__scans__batch_id__restore_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/scans/{batch_id}/pages/{page_number}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Scan Page */
        get: operations["scan_page_api_assignments__assignment_id__scans__batch_id__pages__page_number__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/from-template": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Create From Template */
        post: operations["create_from_template_api_assignments_from_template_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/outline": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Outline */
        get: operations["get_outline_api_assignments__assignment_id__outline_get"];
        /** Save Outline */
        put: operations["save_outline_api_assignments__assignment_id__outline_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/outline/recut": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Retry Recut */
        post: operations["retry_recut_api_assignments__assignment_id__outline_recut_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/template": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Template */
        get: operations["get_template_api_assignments__assignment_id__template_get"];
        /** Replace Template */
        put: operations["replace_template_api_assignments__assignment_id__template_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/outline/overlay": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Overlay */
        get: operations["get_overlay_api_assignments__assignment_id__outline_overlay_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/template/generate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Generate Template */
        post: operations["generate_template_api_assignments__assignment_id__template_generate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/versions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Create Version */
        post: operations["create_version_api_assignments__assignment_id__versions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/versions/{version}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Version */
        delete: operations["delete_version_api_assignments__assignment_id__versions__version__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/roster": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Students */
        get: operations["list_students_api_roster_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/roster/students": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Add Student */
        post: operations["add_student_api_roster_students_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/roster/students/{student_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Edit Student */
        put: operations["edit_student_api_roster_students__student_id__put"];
        post?: never;
        /** Remove Student */
        delete: operations["remove_student_api_roster_students__student_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/roster/import/preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Preview Import */
        post: operations["preview_import_api_roster_import_preview_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/roster/import": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Import Roster */
        post: operations["import_roster_api_roster_import_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/questions/{question_id}/rubric/draft/plan": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Rubric Plan */
        get: operations["rubric_plan_api_assignments__assignment_id__questions__question_id__rubric_draft_plan_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/questions/{question_id}/rubric/draft": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Make Rubric Draft */
        post: operations["make_rubric_draft_api_assignments__assignment_id__questions__question_id__rubric_draft_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/ai-drafts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Draft Job */
        get: operations["draft_job_api_assignments__assignment_id__ai_drafts_get"];
        put?: never;
        /** Start Drafts */
        post: operations["start_drafts_api_assignments__assignment_id__ai_drafts_post"];
        /** Dismiss Drafts */
        delete: operations["dismiss_drafts_api_assignments__assignment_id__ai_drafts_delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/ai-drafts/plan": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Draft Plan */
        get: operations["draft_plan_api_assignments__assignment_id__ai_drafts_plan_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/ai-drafts/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Cancel Drafts */
        post: operations["cancel_drafts_api_assignments__assignment_id__ai_drafts_cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/submissions/{submission_id}/answers/{question_id}/ai-review": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Confirm Draft */
        post: operations["confirm_draft_api_assignments__assignment_id__submissions__submission_id__answers__question_id__ai_review_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/submissions/{submission_id}/student": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Set Student */
        put: operations["set_student_api_assignments__assignment_id__submissions__submission_id__student_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/submissions/{submission_id}/pdf": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Submission Pdf */
        get: operations["submission_pdf_api_assignments__assignment_id__submissions__submission_id__pdf_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/submissions/match": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Match Roster */
        post: operations["match_roster_api_assignments__assignment_id__submissions_match_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/submissions/{submission_id}/cuts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Cuts */
        get: operations["get_cuts_api_assignments__assignment_id__submissions__submission_id__cuts_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/submissions/{submission_id}/pages/{page}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Page Image */
        get: operations["page_image_api_assignments__assignment_id__submissions__submission_id__pages__page__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assignments/{assignment_id}/submissions/{submission_id}/questions/{question_id}/cut": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Save Cut */
        put: operations["save_cut_api_assignments__assignment_id__submissions__submission_id__questions__question_id__cut_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/server": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Info */
        get: operations["info_api_server_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/workspaces": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Workspaces */
        get: operations["list_workspaces_api_workspaces_get"];
        put?: never;
        /** Create Workspace */
        post: operations["create_workspace_api_workspaces_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/workspaces/{workspace_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Update Workspace */
        put: operations["update_workspace_api_workspaces__workspace_id__put"];
        post?: never;
        /** Remove Workspace */
        delete: operations["remove_workspace_api_workspaces__workspace_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/workspaces/{workspace_id}/delete": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Delete Workspace */
        post: operations["delete_workspace_api_workspaces__workspace_id__delete_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AIReview */
        AIReview: {
            /** Expected Revision */
            expected_revision: string;
            /** Expected Context Revision */
            expected_context_revision: string;
        };
        /** AcceptFix */
        AcceptFix: {
            /** Key File */
            key_file?: ("update" | "leave") | null;
        };
        /**
         * AccountRole
         * @description An account on this computer that can open the workspace, and its role.
         *
         *     The account that runs the service owns the workspace and is always an
         *     instructor. Others join through it as graders unless made instructors.
         */
        AccountRole: {
            /** Login */
            login: string;
            /**
             * Role
             * @enum {string}
             */
            role: "instructor" | "grader";
            /**
             * May Change Others
             * @default false
             */
            may_change_others: boolean;
        };
        /**
         * AgentGrade
         * @description One answer an AI assistant graded in its copy, coming home.
         */
        AgentGrade: {
            /** Submission Id */
            submission_id: number;
            /** Question Id */
            question_id: string;
            /** Rubric Labels */
            rubric_labels: string[];
            /**
             * Score Mode
             * @default rubric
             * @enum {string}
             */
            score_mode: "rubric" | "manual";
            /** Points Awarded */
            points_awarded?: number | null;
            /**
             * Analysis
             * @default
             */
            analysis: string;
        };
        /** AgentGradeOutcome */
        AgentGradeOutcome: {
            /** Submission Id */
            submission_id: number;
            /** Question Id */
            question_id: string;
            /**
             * Outcome
             * @enum {string}
             */
            outcome: "saved" | "requested" | "changed" | "refused" | "missing";
            /**
             * Message
             * @default
             */
            message: string;
        };
        /**
         * AgentGrades
         * @description An assistant's copy merged back (`core/agent/workspace.py`).
         *
         *     `actor` names the copy (`agent:<copy>`), which the service treats as a
         *     grader account of its own: it fills what nobody graded, and anything
         *     else becomes a change request for the teacher.
         */
        AgentGrades: {
            /** Actor */
            actor: string;
            /** Grades */
            grades: components["schemas"]["AgentGrade"][];
        };
        /** AgentGradesResult */
        AgentGradesResult: {
            /** Outcomes */
            outcomes: components["schemas"]["AgentGradeOutcome"][];
        };
        /** AnalyzeScan */
        AnalyzeScan: {
            /** Expected Revision */
            expected_revision: number;
            /**
             * Mode
             * @default fixed
             * @enum {string}
             */
            mode: "fixed" | "individual";
            /** Pages Per Submission */
            pages_per_submission?: number | null;
        };
        /** Answer */
        Answer: {
            /** Workspace Id */
            workspace_id: string;
            /** Context Revision */
            context_revision: string;
            /** Revision */
            revision: string;
            /** Submission Id */
            submission_id: number;
            /** Version */
            version: string | null;
            question: components["schemas"]["Question"];
            /** Response Text */
            response_text: string;
            /** Response Image Url */
            response_image_url: string | null;
            /** Response Image Width */
            response_image_width: number | null;
            /** Response Image Height */
            response_image_height: number | null;
            /**
             * Score Mode
             * @enum {string}
             */
            score_mode: "rubric" | "manual";
            /** Points Awarded */
            points_awarded: number | null;
            /** Rubric Labels */
            rubric_labels: string[];
            /** Analysis */
            analysis: string;
        };
        /** AnswerChoice */
        AnswerChoice: {
            /** Label */
            label: string;
            /** Text */
            text: string;
        };
        /** AnswerCuts */
        AnswerCuts: {
            /** Page Count */
            page_count: number;
            /** Questions */
            questions: components["schemas"]["QuestionCutInfo"][];
        };
        /**
         * AnswerFieldInfo
         * @description One question (or part) of the answer key as a place to put an answer.
         */
        AnswerFieldInfo: {
            /** Question Id */
            question_id: string;
            /** Version */
            version?: string | null;
            /** Label */
            label: string;
            /** Prompt */
            prompt: string;
            /** Points */
            points: number;
            /** Choices */
            choices: components["schemas"]["AnswerChoice"][];
            /** Answers */
            answers: string[];
        };
        /**
         * AnswerKeyReplace
         * @description A whole answer key, stored over the one the editor started from.
         */
        AnswerKeyReplace: {
            /** Qa Markdown */
            qa_markdown: string;
            /** Expected Qa Markdown */
            expected_qa_markdown: string;
        };
        /** AnswerKeyReplaced */
        AnswerKeyReplaced: {
            /**
             * Refreshed
             * @default 0
             */
            refreshed: number;
            /**
             * Regraded
             * @default 0
             */
            regraded: number;
        };
        /**
         * AnswersEdit
         * @description Answers for several questions at once, each with what the editor opened.
         */
        AnswersEdit: {
            /** Questions */
            questions: components["schemas"]["QuestionAnswers"][];
        };
        /** Assignment */
        Assignment: {
            /** Id */
            id: string;
            /** Title */
            title: string;
        };
        /** AssignmentInput */
        AssignmentInput: {
            /** Qa Markdown */
            qa_markdown: string;
        };
        /** AssignmentOutline */
        AssignmentOutline: {
            /** Version */
            version: string;
            /** Versions */
            versions: string[];
            /** Versions With Template */
            versions_with_template: string[];
            /** Versions With Regions */
            versions_with_regions: string[];
            template: components["schemas"]["TemplateInfo"] | null;
            outline: components["schemas"]["Outline"];
            /** Revision */
            revision: string;
            lock: components["schemas"]["OutlineLock"] | null;
            writing?: components["schemas"]["WritingOverlay"] | null;
            submissions: components["schemas"]["VersionSubmissions"] | null;
            recut: components["schemas"]["RecutStatus"] | null;
        };
        /** AssignmentPDFInput */
        AssignmentPDFInput: {
            /** Qa Markdown */
            qa_markdown: string;
            /** Version */
            version?: string | null;
        };
        /** AssignmentQuestionStatistics */
        AssignmentQuestionStatistics: {
            /** Prompt */
            prompt: string;
            /** Parent Id */
            parent_id: string | null;
            /** Parent Prompt */
            parent_prompt: string | null;
            /** Submission Id */
            submission_id: number | null;
            scores: components["schemas"]["QuestionStatistics"];
        };
        /** AssignmentSummary */
        AssignmentSummary: {
            /** Id */
            id: string;
            /** Title */
            title: string;
            /** Question Count */
            question_count: number | null;
            /** Possible Points */
            possible_points: number | null;
            /** Version Count */
            version_count: number;
            /** Submission Count */
            submission_count: number;
            /** Graded Submission Count */
            graded_submission_count: number;
            /** Response Count */
            response_count: number;
            /** Graded Response Count */
            graded_response_count: number;
            /** Average Percent */
            average_percent: number | null;
        };
        /** AssignmentUpdate */
        AssignmentUpdate: {
            /** Qa Markdown */
            qa_markdown: string;
            /** Expected Qa Markdown */
            expected_qa_markdown: string;
        };
        /** AssignmentVersionStatistics */
        AssignmentVersionStatistics: {
            /** Version */
            version: string | null;
            scores: components["schemas"]["QuestionStatistics"];
            /** Partial Count */
            partial_count: number;
            /** Ungraded Count */
            ungraded_count: number;
            /** Questions */
            questions: components["schemas"]["AssignmentQuestionStatistics"][];
        };
        /** AssistantCopy */
        AssistantCopy: {
            /** Name */
            name: string;
            /** Path */
            path: string;
            /**
             * Purpose
             * @enum {string}
             */
            purpose: "grading" | "rubrics";
            /** Students */
            students: number;
            /** Ungraded */
            ungraded: number;
            /** Graded By Agent */
            graded_by_agent: number;
            /** Open Suggestions */
            open_suggestions: number;
            /** Mcp Setup */
            mcp_setup: string;
        };
        /** AssistantKeyFolder */
        AssistantKeyFolder: {
            /** Name */
            name: string;
            /** Path */
            path: string;
            /** Has Key */
            has_key: boolean;
        };
        /** AssistantLines */
        AssistantLines: {
            /** Lines */
            lines: string[];
            /**
             * Grades
             * @default 0
             */
            grades: number;
            /**
             * Requests
             * @default 0
             */
            requests: number;
        };
        /** AssistantOverview */
        AssistantOverview: {
            /** Title */
            title: string;
            /** Submission Count */
            submission_count: number;
            /** Unanswered */
            unanswered: number;
            /** Rubric Gaps */
            rubric_gaps: number;
            /** Can Grade */
            can_grade: boolean;
            /** Can Draft Rubrics */
            can_draft_rubrics: boolean;
            /** Key File */
            key_file: string | null;
            /** Output Dir */
            output_dir: string;
            /** Copies */
            copies: components["schemas"]["AssistantCopy"][];
            /** Key Folders */
            key_folders: components["schemas"]["AssistantKeyFolder"][];
            prompts: components["schemas"]["AssistantPrompts"];
        };
        /** AssistantPrompts */
        AssistantPrompts: {
            /** Grading */
            grading: string;
            /** Rubrics */
            rubrics: string;
            /** Key */
            key: string;
        };
        /** AssistantSuggestion */
        AssistantSuggestion: {
            /** Id */
            id: string;
            /** Kind */
            kind: string;
            /** Question */
            question: string;
            /** Version */
            version: string;
            /** Message */
            message: string;
            /** Fix */
            fix: string;
            /** Fixable */
            fixable: boolean;
            /** Decision */
            decision: string;
        };
        /** AuthStatus */
        AuthStatus: {
            /** Enabled */
            enabled: boolean;
            user?: components["schemas"]["AuthUser"] | null;
            /**
             * Admin
             * @default false
             */
            admin: boolean;
            /** Role */
            role?: ("instructor" | "grader") | null;
        };
        /** AuthUser */
        AuthUser: {
            /** Id */
            id: string;
            /** Email */
            email: string;
            /** Name */
            name: string;
        };
        /**
         * ChangeRequest
         * @description A grader's change to a grade someone else gave, waiting for an instructor.
         */
        ChangeRequest: {
            /** Id */
            id: number;
            /** Assignment Id */
            assignment_id: string;
            /** Submission Id */
            submission_id: number;
            /** Question Id */
            question_id: string;
            /** Requested By */
            requested_by: string;
            /** Graded By */
            graded_by: string;
            /** Created */
            created: string;
            /**
             * Status
             * @enum {string}
             */
            status: "pending" | "approved" | "dismissed";
            /** Rubric Labels */
            rubric_labels: string[];
            /** Points Awarded */
            points_awarded: number | null;
            /**
             * Score Mode
             * @enum {string}
             */
            score_mode: "rubric" | "manual";
            /** Analysis */
            analysis: string;
            /**
             * Current Rubric Labels
             * @default []
             */
            current_rubric_labels: string[];
            /** Current Points */
            current_points?: number | null;
            /** Decided By */
            decided_by?: string | null;
        };
        /** CourseDetails */
        CourseDetails: {
            /** Number */
            number: string;
            /** Name */
            name?: string | null;
            /** Term */
            term?: ("winter" | "spring" | "summer" | "fall") | null;
            /** Year */
            year?: number | null;
        };
        /** CutSegment */
        CutSegment: {
            /** Page */
            page: number;
            /** Box */
            box: [
                number,
                number,
                number,
                number
            ];
        };
        /** CutUpdate */
        CutUpdate: {
            /** Segments */
            segments: components["schemas"]["CutSegment"][];
        };
        /** DocumentEdit */
        DocumentEdit: {
            /** Title */
            title: string;
            /** Instructions */
            instructions: string;
            /** Versions */
            versions?: components["schemas"]["VersionEdit"][] | null;
            /** Question Orders */
            question_orders?: components["schemas"]["QuestionOrder"][] | null;
        };
        /** DraftJob */
        DraftJob: {
            /**
             * Status
             * @default starting
             * @enum {string}
             */
            status: "starting" | "running" | "cancelling" | "done" | "failed" | "cancelled";
            /**
             * Message
             * @default
             */
            message: string;
            /** Questions */
            questions: components["schemas"]["QuestionRun"][];
        };
        /** DraftPlan */
        DraftPlan: {
            /** Images */
            images: number;
            /** Calls */
            calls: number;
            /** Provider */
            provider: string;
            /** Confirm */
            confirm: string | null;
        };
        /** FeedbackJob */
        FeedbackJob: {
            /** Assignment Id */
            assignment_id: string;
            /** Submission Id */
            submission_id: number;
            /** Generation */
            generation: number;
            /**
             * Status
             * @enum {string}
             */
            status: "pending" | "running" | "ready" | "failed";
            /** Error */
            error: string;
            /** Artifact */
            artifact: string | null;
        };
        /**
         * FolderRoster
         * @description The class folder's roster file, as a folder session last read it.
         *
         *     `editable` is false when the roster is several files (one per section):
         *     a student added in the browser would have no one file to go into.
         */
        FolderRoster: {
            /** Files */
            files: string[];
            /**
             * Format
             * @enum {string}
             */
            format: "tsv" | "csv";
            /** Editable */
            editable: boolean;
            /** Has Email */
            has_email: boolean;
            /** Students */
            students: number;
            /**
             * Skipped
             * @default 0
             */
            skipped: number;
        };
        /** FolderSessionInfo */
        FolderSessionInfo: {
            /** Assignment Id */
            assignment_id: string;
            /** Assignment Title */
            assignment_title: string;
            /** Folder */
            folder: string;
            roster?: components["schemas"]["FolderRoster"] | null;
        };
        /** FolderSyncResult */
        FolderSyncResult: {
            /**
             * Imported
             * @default 0
             */
            imported: number;
            /**
             * Updated
             * @default 0
             */
            updated: number;
            /**
             * Written
             * @default 0
             */
            written: number;
            /**
             * Failed
             * @default 0
             */
            failed: number;
            /**
             * Problems
             * @default []
             */
            problems: string[];
            /**
             * Roster Changed
             * @default false
             */
            roster_changed: boolean;
        };
        /**
         * FolderWrite
         * @description What happened to the class folder file when a folder session saved a grade.
         *
         *     The grade itself is committed either way; a failed file write only means
         *     the `.submission.md` still has the older value until the next sync.
         */
        FolderWrite: {
            /**
             * Status
             * @enum {string}
             */
            status: "written" | "unchanged" | "failed";
            /** Path */
            path?: string | null;
            /** Message */
            message?: string | null;
        };
        /** GradeEdit */
        GradeEdit: {
            /**
             * Request Id
             * Format: uuid
             */
            request_id: string;
            /** Expected Context Revision */
            expected_context_revision: string;
            /** Expected Revision */
            expected_revision: string;
            /** Rubric Labels */
            rubric_labels: string[];
            /** Analysis */
            analysis: string;
            /**
             * Score Mode
             * @default rubric
             * @enum {string}
             */
            score_mode: "rubric" | "manual";
            /** Points Awarded */
            points_awarded?: number | null;
        };
        /** GradeSaveResult */
        GradeSaveResult: {
            answer: components["schemas"]["Answer"];
            folder?: components["schemas"]["FolderWrite"] | null;
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** IdentityCandidate */
        IdentityCandidate: {
            /** Student Id */
            student_id: string;
            /** Name */
            name: string;
        };
        /** MakeCopy */
        MakeCopy: {
            /**
             * Purpose
             * @default grading
             * @enum {string}
             */
            purpose: "grading" | "rubrics";
            /** Questions */
            questions?: string[];
            /**
             * With Graded
             * @default false
             */
            with_graded: boolean;
        };
        /** NewVersion */
        NewVersion: {
            /** Label */
            label: string;
            /** Copy From */
            copy_from?: string | null;
        };
        /** Outline */
        Outline: {
            /** Questions */
            questions?: components["schemas"]["OutlineQuestion"][];
            name_box?: components["schemas"]["RegionBox"] | null;
            id_box?: components["schemas"]["RegionBox"] | null;
        };
        /** OutlineLock */
        OutlineLock: {
            /**
             * Scope
             * @enum {string}
             */
            scope: "questions" | "outline";
            /** Reason */
            reason: string;
        };
        /** OutlinePart */
        OutlinePart: {
            /** Title */
            title: string;
            /** Points */
            points: number;
            /** Boxes */
            boxes?: components["schemas"]["RegionBox"][];
            /** Id */
            id?: string | null;
        };
        /** OutlineQuestion */
        OutlineQuestion: {
            /** Title */
            title: string;
            /** Points */
            points: number;
            /** Boxes */
            boxes?: components["schemas"]["RegionBox"][];
            /** Id */
            id?: string | null;
            /** Parts */
            parts?: components["schemas"]["OutlinePart"][];
        };
        /** OutlineUpdate */
        OutlineUpdate: {
            /**
             * Version
             * @default
             */
            version: string;
            /** Revision */
            revision: string;
            outline: components["schemas"]["Outline"];
        };
        /** PageSelection */
        "PageSelection-Input": {
            /** Number */
            number: number;
            /**
             * Rotation
             * @default 0
             * @enum {integer}
             */
            rotation: 0 | 90 | 180 | 270;
        };
        /** PageSelection */
        "PageSelection-Output": {
            /** Number */
            number: number;
            /**
             * Rotation
             * @default 0
             * @enum {integer}
             */
            rotation: 0 | 90 | 180 | 270;
        };
        /** PipelineOutput */
        PipelineOutput: {
            /** Qa Markdown */
            qa_markdown: string;
            /** Submissions Dir */
            submissions_dir: string;
        };
        /** PipelinePublication */
        PipelinePublication: {
            assignment: components["schemas"]["Assignment"];
            /** Submission Count */
            submission_count: number;
        };
        /** ProcessScan */
        ProcessScan: {
            /** Expected Revision */
            expected_revision: number;
            /**
             * Acknowledge Findings
             * @default false
             */
            acknowledge_findings: boolean;
            /** Assignment Version */
            assignment_version?: string | null;
            /** Group Versions */
            group_versions?: {
                [key: string]: string | null;
            };
        };
        /** QAChoice */
        QAChoice: {
            /** Label */
            label: string;
            /** Text */
            text: string;
        };
        /** QADocument */
        QADocument: {
            /** Questions */
            questions: components["schemas"]["QAQuestion"][];
            /** Title */
            title?: string | null;
            /** Instructions */
            instructions?: string | null;
            /** Continued Page Header */
            continued_page_header?: string | null;
            /** Versions */
            versions?: string[];
            /** Version Questions */
            version_questions?: {
                [key: string]: components["schemas"]["QAQuestion"][];
            };
            /**
             * Questions Start Page
             * @default 1
             */
            questions_start_page: number;
        };
        /** QAErrorLocation */
        QAErrorLocation: {
            /** Line */
            line?: number | null;
            /**
             * Version
             * @default
             */
            version: string;
            /** Question Path */
            question_path?: number[];
            /** Rubric Path */
            rubric_path?: number[] | null;
        };
        /** QALineNote */
        QALineNote: {
            /** Line */
            line: number;
            /**
             * Kind
             * @enum {string}
             */
            kind: "continuation" | "ignored";
            /** Message */
            message: string;
        };
        /** QAPreview */
        QAPreview: {
            document: components["schemas"]["QADocument"];
            /** Warnings */
            warnings: string[];
            /** Notes */
            notes: components["schemas"]["QALineNote"][];
        };
        /** QAQuestion */
        QAQuestion: {
            /** Id */
            id: string;
            /** Prompt */
            prompt: string;
            /** Points */
            points: number;
            /** Answers */
            answers?: string[];
            /** Choices */
            choices?: components["schemas"]["QAChoice"][];
            /** Correct Choice Label */
            correct_choice_label?: string | null;
            /**
             * Correct Choice Labels
             * @default []
             */
            correct_choice_labels: string[];
            /** Rubric */
            rubric?: components["schemas"]["QARubricItem-Output"][];
            /** Image Markdown */
            image_markdown?: string | null;
            /** Subquestions */
            subquestions?: components["schemas"]["QASubquestion"][];
            /**
             * Outcomes
             * @default []
             */
            outcomes: string[];
            /** Source Line */
            source_line?: number | null;
        };
        /** QARubricItem */
        "QARubricItem-Input": {
            /** Label */
            label: string;
            /** Points Delta */
            points_delta?: number | null;
            /** Notes */
            notes?: string[];
            /** Subitems */
            subitems?: components["schemas"]["QARubricItem-Input"][];
            /** Default Comment */
            default_comment?: string | null;
            /** Source Line */
            source_line?: number | null;
        };
        /** QARubricItem */
        "QARubricItem-Output": {
            /** Label */
            label: string;
            /** Points Delta */
            points_delta?: number | null;
            /** Notes */
            notes?: string[];
            /** Subitems */
            subitems?: components["schemas"]["QARubricItem-Output"][];
            /** Default Comment */
            default_comment?: string | null;
            /** Source Line */
            source_line?: number | null;
        };
        /** QASubquestion */
        QASubquestion: {
            /** Id */
            id: string;
            /** Prompt */
            prompt: string;
            /** Points */
            points: number;
            /** Label */
            label?: string | null;
            /** Answers */
            answers?: string[];
            /** Choices */
            choices?: components["schemas"]["QAChoice"][];
            /** Correct Choice Label */
            correct_choice_label?: string | null;
            /**
             * Correct Choice Labels
             * @default []
             */
            correct_choice_labels: string[];
            /** Rubric */
            rubric?: components["schemas"]["QARubricItem-Output"][];
            /** Image Markdown */
            image_markdown?: string | null;
            /**
             * Outcomes
             * @default []
             */
            outcomes: string[];
            /** Source Line */
            source_line?: number | null;
        };
        /** Question */
        Question: {
            /** Id */
            id: string;
            /** Prompt */
            prompt: string;
            /** Possible Points */
            possible_points: number;
            /**
             * Question Type
             * @enum {string}
             */
            question_type: "free_response" | "multiple_choice" | "multiple_answer" | "numeric";
            /** Expected Answers */
            expected_answers: string[];
            /** Rubric */
            rubric: components["schemas"]["RubricOption"][];
        };
        /** QuestionAnswers */
        QuestionAnswers: {
            /** Question Id */
            question_id: string;
            /** Version */
            version?: string | null;
            /** Answers */
            answers: string[];
            /** Expected Answers */
            expected_answers: string[];
        };
        /** QuestionCutInfo */
        QuestionCutInfo: {
            /** Question Id */
            question_id: string;
            /** Segments */
            segments: components["schemas"]["CutSegment"][];
            /** Found */
            found: boolean;
            /**
             * By
             * @enum {string}
             */
            by: "numbers" | "guess" | "person" | "";
        };
        /** QuestionEdit */
        QuestionEdit: {
            /** Source Line */
            source_line: number;
            /** Prompt */
            prompt: string;
            /** Points */
            points: number;
            /** Answers */
            answers: string[];
            /** Rubric */
            rubric: components["schemas"]["QARubricItem-Input"][];
            /** Choices */
            choices?: components["schemas"]["QAChoice"][] | null;
            /** Correct Choice Labels */
            correct_choice_labels?: string[] | null;
            /** Version */
            version?: string | null;
            /**
             * Remove
             * @default false
             */
            remove: boolean;
        };
        /** QuestionOrder */
        QuestionOrder: {
            /** Version */
            version: string;
            /** Source Lines */
            source_lines: number[];
            /** Parent Source Line */
            parent_source_line?: number | null;
        };
        /** QuestionRun */
        QuestionRun: {
            /** Question Id */
            question_id: string;
            /**
             * Status
             * @default queued
             * @enum {string}
             */
            status: "queued" | "reading" | "drafting" | "done" | "skipped" | "stopped";
            /**
             * Done
             * @default 0
             */
            done: number;
            /**
             * Total
             * @default 0
             */
            total: number;
            /**
             * Read
             * @default 0
             */
            read: number;
            /**
             * Unreadable
             * @default 0
             */
            unreadable: number;
            /**
             * Drafted
             * @default 0
             */
            drafted: number;
            /**
             * Low Confidence
             * @default 0
             */
            low_confidence: number;
            /**
             * Errors
             * @default 0
             */
            errors: number;
            /**
             * Skipped
             * @default 0
             */
            skipped: number;
        };
        /** QuestionStatistics */
        QuestionStatistics: {
            /** Question Id */
            question_id: string;
            /** Possible Points */
            possible_points: number;
            /** Total Submissions */
            total_submissions: number;
            /** Graded Count */
            graded_count: number;
            /** Ungraded Count */
            ungraded_count: number;
            /** Average */
            average: number | null;
            /** Median */
            median: number | null;
            /** Std Dev */
            std_dev: number | null;
            /** Minimum */
            minimum: number | null;
            /** Maximum */
            maximum: number | null;
            /** Q1 */
            q1: number | null;
            /** Q3 */
            q3: number | null;
            /** Average Percent */
            average_percent: number | null;
            /** Full Credit Count */
            full_credit_count: number;
            /** Zero Score Count */
            zero_score_count: number;
            /** Buckets */
            buckets: components["schemas"]["ScoreBucket"][];
        };
        /** RecutFailure */
        RecutFailure: {
            /** Submission Id */
            submission_id: number;
            /** Student Name */
            student_name: string;
            /** Error */
            error: string;
        };
        /** RecutStatus */
        RecutStatus: {
            /** Done */
            done: number;
            /** Remaining */
            remaining: number;
            /** Failures */
            failures: components["schemas"]["RecutFailure"][];
        };
        /** RegionBox */
        RegionBox: {
            /** Page */
            page: number;
            /** Bbox */
            bbox: [
                number,
                number,
                number,
                number
            ];
        };
        /**
         * RegradeResult
         * @description What grading a class folder again with its answer key did.
         *
         *     `updated` counts the grades that changed; `kept` the grades a person
         *     gave that grading would have scored otherwise and left alone; `problems`
         *     names anything that could not be read, graded or brought back into the
         *     browser.
         */
        RegradeResult: {
            /**
             * Files
             * @default 0
             */
            files: number;
            /**
             * Updated
             * @default 0
             */
            updated: number;
            /**
             * Kept
             * @default 0
             */
            kept: number;
            /**
             * Problems
             * @default []
             */
            problems: string[];
        };
        /**
         * ReplaceSubmissions
         * @description Submissions whose files were read again (two pieces of one paper the
         *     splitter cut apart, now joined): drop them and publish what the folder
         *     holds now. Keys are `pipeline:<path in the submissions folder>`.
         */
        ReplaceSubmissions: {
            /** Source Keys */
            source_keys: string[];
        };
        /** ReplacedSubmissions */
        ReplacedSubmissions: {
            /** Submission Ids */
            submission_ids: {
                [key: string]: number | null;
            };
            /**
             * Problems
             * @default []
             */
            problems: string[];
        };
        /** ReviewScan */
        ReviewScan: {
            /** Expected Revision */
            expected_revision: number;
            /** Groups */
            groups: components["schemas"]["PageSelection-Input"][][];
            /** Excluded Pages */
            excluded_pages?: number[];
        };
        /** RosterImport */
        RosterImport: {
            /** Added */
            added: components["schemas"]["StudentDetails"][];
            /** Updated */
            updated: components["schemas"]["RosterUpdate"][];
            /** Unchanged */
            unchanged: number;
            /** Problems */
            problems: components["schemas"]["RosterProblem"][];
            /** Fingerprint */
            fingerprint: string;
        };
        /** RosterMatches */
        RosterMatches: {
            /** Matched */
            matched: number;
            /** Ambiguous */
            ambiguous: number;
            /** Unmatched */
            unmatched: number;
        };
        /** RosterProblem */
        RosterProblem: {
            /** Row */
            row?: number | null;
            /** Message */
            message: string;
        };
        /** RosterStudent */
        RosterStudent: {
            /** Student Id */
            student_id: string;
            /** Name */
            name: string;
        };
        /** RosterUpdate */
        RosterUpdate: {
            before: components["schemas"]["StudentDetails"];
            after: components["schemas"]["StudentDetails"];
        };
        /** RubricDraftInput */
        RubricDraftInput: {
            /** Version */
            version?: string | null;
            /** Answers */
            answers?: string[] | null;
            /** Expected Answers */
            expected_answers: string[];
            /**
             * Send To Cloud
             * @default false
             */
            send_to_cloud: boolean;
        };
        /** RubricDraftResult */
        RubricDraftResult: {
            /** Rubric */
            rubric: components["schemas"]["QARubricItem-Output"][];
            /** Rationale */
            rationale: string;
            /** Sample Count */
            sample_count: number;
            /** Student Count */
            student_count: number;
        };
        /**
         * RubricEdit
         * @description One question's rubric as the editor leaves it, and as it found it.
         *
         *     `expected_rubric` is what the editor opened; the edit is refused if the
         *     question's rubric is no longer that, so two people (or the browser and
         *     the terminal app) cannot silently overwrite each other.
         */
        RubricEdit: {
            /** Version */
            version?: string | null;
            /** Rubric */
            rubric: components["schemas"]["QARubricItem-Input"][];
            /** Expected Rubric */
            expected_rubric: components["schemas"]["QARubricItem-Input"][];
            /** Answers */
            answers?: string[] | null;
            /** Expected Answers */
            expected_answers?: string[] | null;
        };
        /** RubricEditResult */
        RubricEditResult: {
            /** Changed */
            changed: boolean;
            /**
             * Regraded
             * @default 0
             */
            regraded: number;
            /**
             * Problems
             * @default []
             */
            problems: string[];
        };
        /** RubricOption */
        RubricOption: {
            /** Label */
            label: string;
            /** Points Delta */
            points_delta: number;
            /**
             * Kind
             * @enum {string}
             */
            kind: "correct" | "partial" | "incorrect" | "bonus";
            /**
             * Selection Mode
             * @enum {string}
             */
            selection_mode: "exclusive" | "checklist";
            /** Default Comment */
            default_comment: string | null;
        };
        /** ScanBatch */
        ScanBatch: {
            /** Id */
            id: string;
            /** Filename */
            filename: string;
            /** Sha256 */
            sha256: string;
            /** Page Count */
            page_count: number;
            /** Created At */
            created_at: string;
            /**
             * Status
             * @default uploaded
             * @enum {string}
             */
            status: "uploaded" | "checking" | "review" | "queued" | "processing" | "ready" | "failed" | "removed";
            /**
             * Revision
             * @default 1
             */
            revision: number;
            /**
             * Mode
             * @default fixed
             * @enum {string}
             */
            mode: "automatic" | "fixed" | "individual";
            /** Pages Per Submission */
            pages_per_submission: number | null;
            /** Groups */
            groups: components["schemas"]["ScanGroup"][];
            /** Excluded Pages */
            excluded_pages: number[];
            /** Findings */
            findings: components["schemas"]["ScanFinding"][];
            /**
             * Message
             * @default Choose how to separate this scan.
             */
            message: string;
            /**
             * Started
             * @default false
             */
            started: boolean;
            /** Assignment Version */
            assignment_version: string | null;
            /** Template Scores */
            template_scores: {
                [key: string]: {
                    [key: string]: number[];
                };
            };
        };
        /** ScanFinding */
        ScanFinding: {
            /** Page */
            page: number | null;
            /** Severity */
            severity: string;
            /** Detail */
            detail: string;
        };
        /** ScanGroup */
        ScanGroup: {
            /** Key */
            key: string;
            /** Pages */
            pages: components["schemas"]["PageSelection-Output"][];
            /** Submission Id */
            submission_id: number | null;
            /** Scan Warnings */
            scan_warnings: string[];
            /**
             * Error
             * @default
             */
            error: string;
            /** Assignment Version */
            assignment_version: string | null;
            /** Matched Version */
            matched_version: string | null;
            student: components["schemas"]["RosterStudent"] | null;
        };
        /** ScanList */
        ScanList: {
            /** Batches */
            batches: components["schemas"]["ScanBatch"][];
            /**
             * Max File Bytes
             * @default 262144000
             */
            max_file_bytes: number;
            /**
             * Max Pages
             * @default 3000
             */
            max_pages: number;
        };
        /** ScanRevision */
        ScanRevision: {
            /** Expected Revision */
            expected_revision: number;
        };
        /** ScoreBucket */
        ScoreBucket: {
            /** Label */
            label: string;
            /** Count */
            count: number;
        };
        /** SharingInfo */
        SharingInfo: {
            /** Owner */
            owner: string;
            /** Group */
            group: string | null;
            /** Accounts */
            accounts: components["schemas"]["AccountRole"][];
        };
        /** SharingUpdate */
        SharingUpdate: {
            /** Group */
            group?: string | null;
            /**
             * Off
             * @default false
             */
            off: boolean;
            /**
             * Accounts
             * @default []
             */
            accounts: components["schemas"]["AccountRole"][];
        };
        /** Staff */
        Staff: {
            /** Domain */
            domain: string;
            /** Admins */
            admins: string[];
            /** Staff */
            staff: components["schemas"]["StaffMember"][];
        };
        /** StaffEmail */
        StaffEmail: {
            /** Email */
            email: string;
        };
        /** StaffMember */
        StaffMember: {
            /** Email */
            email: string;
            /**
             * Role
             * @enum {string}
             */
            role: "instructor" | "grader";
        };
        /** Student */
        Student: {
            /** Sid */
            sid: string;
            /**
             * First Name
             * @default
             */
            first_name: string;
            /**
             * Last Name
             * @default
             */
            last_name: string;
            /** Email */
            email?: string | null;
            /** Id */
            id: string;
            /** Revision */
            revision: number;
        };
        /**
         * StudentChange
         * @description A roster student after an edit, and what the edit did beyond the roster.
         *
         *     Submissions already matched to the student (they carry the student's ID)
         *     follow a changed name or ID, so the roster and the graded work never
         *     name the same person two ways. `renamed` counts them. `problems` is for
         *     a folder session, where each one is also a file that has to be written.
         */
        StudentChange: {
            /** Sid */
            sid: string;
            /**
             * First Name
             * @default
             */
            first_name: string;
            /**
             * Last Name
             * @default
             */
            last_name: string;
            /** Email */
            email?: string | null;
            /** Id */
            id: string;
            /** Revision */
            revision: number;
            /**
             * Renamed
             * @default 0
             */
            renamed: number;
            /**
             * Problems
             * @default []
             */
            problems: string[];
        };
        /** StudentDetails */
        StudentDetails: {
            /** Sid */
            sid: string;
            /**
             * First Name
             * @default
             */
            first_name: string;
            /**
             * Last Name
             * @default
             */
            last_name: string;
            /** Email */
            email?: string | null;
        };
        /** StudentEdit */
        StudentEdit: {
            /** Sid */
            sid: string;
            /**
             * First Name
             * @default
             */
            first_name: string;
            /**
             * Last Name
             * @default
             */
            last_name: string;
            /** Email */
            email?: string | null;
            /** Expected Revision */
            expected_revision: number;
        };
        /** StudentUpdate */
        StudentUpdate: {
            /** Student Name */
            student_name: string;
            /** Student Id */
            student_id: string;
        };
        /** Submission */
        Submission: {
            /**
             * Student Name
             * @default
             */
            student_name: string;
            /**
             * Student Id
             * @default
             */
            student_id: string;
            /** Id */
            id: number;
            /** Version */
            version: string | null;
            /** Name Image Url */
            name_image_url: string | null;
            /** Id Image Url */
            id_image_url: string | null;
            /** Match Percent */
            match_percent: number | null;
            /** Candidates */
            candidates: components["schemas"]["IdentityCandidate"][];
            /** Question Scores */
            question_scores: {
                [key: string]: number | null;
            };
        };
        /** TemplateInfo */
        TemplateInfo: {
            /** Filename */
            filename: string;
            /** Sha256 */
            sha256: string;
            /** Page Count */
            page_count: number;
        };
        /** UseKey */
        UseKey: {
            /** Name */
            name: string;
            /** Key File */
            key_file?: ("update" | "leave") | null;
            /**
             * Replace
             * @default false
             */
            replace: boolean;
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
            /** Input */
            input?: unknown;
            /** Context */
            ctx?: Record<string, never>;
        };
        /** VersionEdit */
        VersionEdit: {
            /** Key */
            key: string;
            /** Original Label */
            original_label: string | null;
            /** Label */
            label: string;
        };
        /** VersionSubmissions */
        VersionSubmissions: {
            /** Count */
            count: number;
            /** Rematchable */
            rematchable: number;
            /** Graded */
            graded: {
                [key: string]: number;
            };
        };
        /**
         * Viewer
         * @description Who this request comes from, as the service sees it.
         */
        Viewer: {
            /** Login */
            login: string;
            /**
             * Role
             * @enum {string}
             */
            role: "instructor" | "grader";
            /** Owner */
            owner: string;
            /** May Change Others */
            may_change_others: boolean;
        };
        /** VisualEditInput */
        VisualEditInput: {
            /** Qa Markdown */
            qa_markdown: string;
            /** Edits */
            edits: components["schemas"]["QuestionEdit"][];
            metadata?: components["schemas"]["DocumentEdit"] | null;
        };
        /** VisualEditResult */
        VisualEditResult: {
            /** Qa Markdown */
            qa_markdown: string;
            preview: components["schemas"]["QAPreview"] | null;
            /** Validation Error */
            validation_error: string | null;
            validation_location?: components["schemas"]["QAErrorLocation"] | null;
        };
        /** WorkspaceInfo */
        WorkspaceInfo: {
            /** Id */
            id: string;
            course: components["schemas"]["CourseDetails"];
            /** Actor */
            actor: string;
            /** Event Cursor */
            event_cursor: number;
            folder_session?: components["schemas"]["FolderSessionInfo"] | null;
        };
        /** WritingOverlay */
        WritingOverlay: {
            /** Revision */
            revision: string;
            /** Submissions */
            submissions: number;
        };
        /** CourseForm */
        CourseForm: {
            /** Number */
            number: string;
            /** Name */
            name: string;
            /** Term */
            term?: ("winter" | "spring" | "summer" | "fall") | null;
            /** Year */
            year?: number | null;
        };
        /** DeleteCourse */
        DeleteCourse: {
            /** Number */
            number: string;
        };
        /** ServerInfo */
        ServerInfo: {
            /** Id */
            id: string;
        };
        /** WorkspaceSummary */
        WorkspaceSummary: {
            /** Number */
            number: string;
            /** Name */
            name?: string | null;
            /** Term */
            term?: ("winter" | "spring" | "summer" | "fall") | null;
            /** Year */
            year?: number | null;
            /** Id */
            id: string;
            /** Url */
            url: string;
            /** Last Opened */
            last_opened: string | null;
            /** Available */
            available: boolean;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    auth_status_auth_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthStatus"];
                };
            };
        };
    };
    logout_auth_logout_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    staff_api_staff_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Staff"];
                };
            };
        };
    };
    add_staff_api_staff_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StaffMember"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Staff"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_staff_role_api_staff_role_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StaffMember"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Staff"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_staff_api_staff_remove_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StaffEmail"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Staff"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_workspace_api_workspace_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WorkspaceInfo"];
                };
            };
        };
    };
    sync_folder_session_api_folder_session_sync_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FolderSyncResult"];
                };
            };
        };
    };
    convert_folder_session_api_folder_session_convert_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WorkspaceInfo"];
                };
            };
        };
    };
    assignments_api_assignments_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Assignment"][];
                };
            };
        };
    };
    create_assignment_api_assignments_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AssignmentInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Assignment"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    assignment_summaries_api_assignment_summaries_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssignmentSummary"][];
                };
            };
        };
    };
    import_submissions_api_assignments__assignment_id__imports_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PipelineOutput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PipelinePublication"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    preview_api_drafts_preview_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AssignmentInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QAPreview"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    edit_preview_api_drafts_edit_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["VisualEditInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VisualEditResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    preview_pdf_api_drafts_pdf_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AssignmentPDFInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/pdf": Blob;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_assignment_api_assignments__assignment_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AssignmentUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Assignment"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_assignment_api_assignments__assignment_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_rubric_api_assignments__assignment_id__questions__question_id__rubric_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                question_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RubricEdit"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RubricEditResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    answer_fields_of_api_assignments__assignment_id__answer_fields_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnswerFieldInfo"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_answers_api_assignments__assignment_id__answers_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AnswersEdit"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RubricEditResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    regrade_api_assignments__assignment_id__regrade_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RegradeResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    source_api_assignments__assignment_id__source_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssignmentInput"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    qa_api_assignments__assignment_id__qa_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QAPreview"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    pdf_api_assignments__assignment_id__pdf_get: {
        parameters: {
            query?: {
                version?: string | null;
            };
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    submissions_api_assignments__assignment_id__submissions_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Submission"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    statistics_api_assignments__assignment_id__statistics_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssignmentVersionStatistics"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    questions_api_assignments__assignment_id__submissions__submission_id__questions_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                submission_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Question"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    answers_api_assignments__assignment_id__submissions__submission_id__answers_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                submission_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Answer"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    document_api_assignments__assignment_id__submissions__submission_id__document_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                submission_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    answer_api_assignments__assignment_id__submissions__submission_id__answers__question_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                submission_id: number;
                question_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Answer"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_api_assignments__assignment_id__submissions__submission_id__answers__question_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                submission_id: number;
                question_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["GradeEdit"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GradeSaveResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    me_api_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Viewer"];
                };
            };
        };
    };
    get_sharing_api_sharing_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SharingInfo"];
                };
            };
        };
    };
    put_sharing_api_sharing_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SharingUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SharingInfo"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_change_requests_api_assignments__assignment_id__change_requests_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChangeRequest"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    decide_change_request_api_assignments__assignment_id__change_requests__request_id___decision__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                request_id: number;
                decision: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChangeRequest"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_agent_grades_api_assignments__assignment_id__agent_grades_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AgentGrades"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentGradesResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    replace_assignment_key_api_assignments__assignment_id__answer_key_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AnswerKeyReplace"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnswerKeyReplaced"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    assistant_overview_api_assignments__assignment_id__assistant_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistantOverview"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    make_copy_api_assignments__assignment_id__assistant_copies_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MakeCopy"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistantCopy"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_copy_api_assignments__assignment_id__assistant_copies__name__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                name: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    preview_merge_api_assignments__assignment_id__assistant_copies__name__merge_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                name: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistantLines"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    merge_copy_api_assignments__assignment_id__assistant_copies__name__merge_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                name: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistantLines"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    copy_suggestions_api_assignments__assignment_id__assistant_copies__name__suggestions_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                name: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistantSuggestion"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    accept_fix_api_assignments__assignment_id__assistant_copies__name__suggestions__suggestion_id__accept_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                name: string;
                suggestion_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AcceptFix"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistantLines"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    dismiss_fix_api_assignments__assignment_id__assistant_copies__name__suggestions__suggestion_id__dismiss_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                name: string;
                suggestion_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistantLines"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    make_key_folder_api_assignments__assignment_id__assistant_key_folders_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistantKeyFolder"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    use_key_folder_api_assignments__assignment_id__assistant_key_folders_use_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UseKey"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistantLines"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    replace_submissions_api_assignments__assignment_id__submissions_replace_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReplaceSubmissions"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReplacedSubmissions"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    asset_api_assets__name__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                name: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    job_status_api_jobs_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FeedbackJob"][];
                };
            };
        };
    };
    feedback_api_assignments__assignment_id__submissions__submission_id__feedback_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                submission_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    feedback_archive_api_assignments__assignment_id__feedback_get: {
        parameters: {
            query: {
                submission: number[];
            };
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    retry_api_jobs__assignment_id___submission_id__retry_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                submission_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    events_api_events_get: {
        parameters: {
            query?: {
                after?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_scans_api_assignments__assignment_id__scans_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScanList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    upload_scan_api_assignments__assignment_id__scans_post: {
        parameters: {
            query: {
                filename: string;
                student_id?: string | null;
                assignment_version?: string | null;
            };
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/pdf": Blob;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScanBatch"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    analyze_scan_api_assignments__assignment_id__scans__batch_id__analyze_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                batch_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AnalyzeScan"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScanBatch"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    review_scan_api_assignments__assignment_id__scans__batch_id__groups_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                batch_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReviewScan"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScanBatch"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    process_scan_api_assignments__assignment_id__scans__batch_id__process_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                batch_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProcessScan"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScanBatch"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    scan_pdf_api_assignments__assignment_id__scans__batch_id__pdf_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                batch_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_scan_api_assignments__assignment_id__scans__batch_id__remove_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                batch_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ScanRevision"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScanBatch"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_scan_api_assignments__assignment_id__scans__batch_id__delete: {
        parameters: {
            query: {
                expected_revision: number;
            };
            header?: never;
            path: {
                assignment_id: string;
                batch_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    restore_scan_api_assignments__assignment_id__scans__batch_id__restore_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                batch_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ScanRevision"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScanBatch"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    scan_page_api_assignments__assignment_id__scans__batch_id__pages__page_number__get: {
        parameters: {
            query?: {
                size?: "small" | "large";
            };
            header?: never;
            path: {
                assignment_id: string;
                batch_id: string;
                page_number: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_from_template_api_assignments_from_template_post: {
        parameters: {
            query: {
                title: string;
                filename: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/pdf": Blob;
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Assignment"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_outline_api_assignments__assignment_id__outline_get: {
        parameters: {
            query?: {
                version?: string | null;
            };
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssignmentOutline"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_outline_api_assignments__assignment_id__outline_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OutlineUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssignmentOutline"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    retry_recut_api_assignments__assignment_id__outline_recut_post: {
        parameters: {
            query?: {
                version?: string | null;
            };
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssignmentOutline"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_template_api_assignments__assignment_id__template_get: {
        parameters: {
            query?: {
                version?: string | null;
            };
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/pdf": Blob;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    replace_template_api_assignments__assignment_id__template_put: {
        parameters: {
            query: {
                filename: string;
                version?: string | null;
            };
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/pdf": Blob;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssignmentOutline"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_overlay_api_assignments__assignment_id__outline_overlay_get: {
        parameters: {
            query: {
                page: number;
                version?: string | null;
            };
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "image/png": Blob;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    generate_template_api_assignments__assignment_id__template_generate_post: {
        parameters: {
            query?: {
                version?: string | null;
            };
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssignmentOutline"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_version_api_assignments__assignment_id__versions_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewVersion"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssignmentOutline"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_version_api_assignments__assignment_id__versions__version__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                version: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssignmentOutline"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_students_api_roster_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Student"][];
                };
            };
        };
    };
    add_student_api_roster_students_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StudentDetails"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Student"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    edit_student_api_roster_students__student_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                student_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StudentEdit"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudentChange"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_student_api_roster_students__student_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                student_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    preview_import_api_roster_import_preview_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "text/csv": Blob;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RosterImport"];
                };
            };
        };
    };
    import_roster_api_roster_import_post: {
        parameters: {
            query: {
                expected: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "text/csv": Blob;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RosterImport"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    rubric_plan_api_assignments__assignment_id__questions__question_id__rubric_draft_plan_get: {
        parameters: {
            query?: {
                version?: string | null;
            };
            header?: never;
            path: {
                assignment_id: string;
                question_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DraftPlan"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    make_rubric_draft_api_assignments__assignment_id__questions__question_id__rubric_draft_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                question_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RubricDraftInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RubricDraftResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    draft_job_api_assignments__assignment_id__ai_drafts_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DraftJob"] | null;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_drafts_api_assignments__assignment_id__ai_drafts_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DraftJob"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    dismiss_drafts_api_assignments__assignment_id__ai_drafts_delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    draft_plan_api_assignments__assignment_id__ai_drafts_plan_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DraftPlan"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    cancel_drafts_api_assignments__assignment_id__ai_drafts_cancel_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    confirm_draft_api_assignments__assignment_id__submissions__submission_id__answers__question_id__ai_review_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                submission_id: number;
                question_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AIReview"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GradeSaveResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_student_api_assignments__assignment_id__submissions__submission_id__student_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                submission_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StudentUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Submission"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    submission_pdf_api_assignments__assignment_id__submissions__submission_id__pdf_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                submission_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/pdf": Blob;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    match_roster_api_assignments__assignment_id__submissions_match_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RosterMatches"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_cuts_api_assignments__assignment_id__submissions__submission_id__cuts_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                submission_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnswerCuts"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    page_image_api_assignments__assignment_id__submissions__submission_id__pages__page__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                submission_id: number;
                page: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "image/png": Blob;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_cut_api_assignments__assignment_id__submissions__submission_id__questions__question_id__cut_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                submission_id: number;
                question_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CutUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnswerCuts"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    info_api_server_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ServerInfo"];
                };
            };
        };
    };
    list_workspaces_api_workspaces_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WorkspaceSummary"][];
                };
            };
        };
    };
    create_workspace_api_workspaces_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CourseForm"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WorkspaceSummary"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_workspace_api_workspaces__workspace_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                workspace_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CourseForm"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WorkspaceSummary"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_workspace_api_workspaces__workspace_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                workspace_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_workspace_api_workspaces__workspace_id__delete_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                workspace_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DeleteCourse"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
}
