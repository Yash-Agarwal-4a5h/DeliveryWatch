-- Optional Cortex call. Uses credits. Only use approved, de-identified text.
SELECT oid, review_text,
  AI_CLASSIFY(review_text, ['delivery delay','product damage','other']):labels[0]::STRING AS complaint
FROM current_delivery WHERE rating<=2 AND review_text IS NOT NULL;
