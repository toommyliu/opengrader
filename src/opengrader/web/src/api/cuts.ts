import { queryOptions } from '@tanstack/react-query';
import { client, readData, workspaceUrl } from './client';
import type { components } from './schema';

async function fetchCuts(
  assignmentId: string,
  submissionId: number,
  signal?: AbortSignal
) {
  return readData(
    await client.GET(
      '/api/assignments/{assignment_id}/submissions/{submission_id}/cuts',
      {
        params: {
          path: { assignment_id: assignmentId, submission_id: submissionId },
        },
        signal,
      }
    )
  );
}

export type AnswerCuts = Awaited<ReturnType<typeof fetchCuts>>;
export type QuestionCut = AnswerCuts['questions'][number];
export type CutSegment = components['schemas']['CutSegment'];

/**
 * Where each answer of a submission is cut from its pages. Only a class
 * folder opened from classic has these (409 otherwise), so the query never
 * retries: no answer means the editor is not offered.
 */
export function answerCutsQuery(assignmentId: string, submissionId: number) {
  return queryOptions({
    queryKey: ['assignments', assignmentId, 'cuts', submissionId],
    retry: false,
    queryFn: ({ signal }) => fetchCuts(assignmentId, submissionId, signal),
  });
}

export function pageImageUrl(
  assignmentId: string,
  submissionId: number,
  page: number
) {
  return workspaceUrl(
    `/api/assignments/${encodeURIComponent(assignmentId)}/submissions/${submissionId}/pages/${page}`
  );
}

export async function saveAnswerCut(
  assignmentId: string,
  submissionId: number,
  questionId: string,
  segments: CutSegment[]
) {
  return readData(
    await client.PUT(
      '/api/assignments/{assignment_id}/submissions/{submission_id}/questions/{question_id}/cut',
      {
        params: {
          path: {
            assignment_id: assignmentId,
            submission_id: submissionId,
            question_id: questionId,
          },
        },
        body: { segments },
      }
    )
  );
}
