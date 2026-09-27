# ERNIE-RNA MCP Server Test Prompts

## Test Information
- **Server Name**: ERNIE-RNA
- **Version**: 1.0.0
- **Test Date**: 2025-12-25
- **Total Tools**: 17

## Installation Verification

### Prompt 1: Tool Discovery
```
What MCP tools are available from ERNIE-RNA? Give me a brief description of each tool and organize them by category.
```

**Expected Response**: Should list all 17 tools organized in categories:
- Job Management (6 tools)
- Sync Analysis (4 tools)
- Submit Analysis (1 tool)
- Batch Processing (4 tools)
- Utilities (2 tools)

### Prompt 2: Server Information
```
Use the get_tool_info tool to show me detailed information about the ERNIE-RNA server capabilities.
```

**Expected Response**: Should return structured information about server name, version, tool categories, and workflow examples.

## Sync Tool Tests (Fast Operations)

### Prompt 3: List Example Files
```
Use the list_example_files tool to show me what test data is available for ERNIE-RNA analysis.
```

**Expected Response**: Should list files in examples/data directory with their types and sizes.

### Prompt 4: RNA Embeddings Extraction
```
Use the extract_rna_embeddings tool with the following parameters:
- input_file: examples/data/test_seqs.txt
- embedding_type: cls
- mock_mode: true
```

**Expected Response**: Should complete within 5 seconds and return:
- status: "success"
- embedding results
- output file path (.npz file)

### Prompt 5: MRL Prediction
```
Use the predict_mrl tool to analyze the 5' UTR sequences in examples/data/MRL_data/seqs.fasta with mock_mode=true.
```

**Expected Response**: Should complete within 5 seconds and return:
- status: "success"
- MRL prediction results
- output file path (.csv file)

### Prompt 6: 3D Closeness Prediction
```
Use the predict_3d_closeness tool on examples/data/test_seqs.txt with mock_mode=true and visualization=false.
```

**Expected Response**: Should complete within 8 seconds and return:
- status: "success"
- 3D closeness results
- output file path (.npy file)

### Prompt 7: Secondary Structure Prediction (Sync)
```
Use the predict_secondary_structure tool on examples/data/ss_prediction/bpRNA-1m_testseqs.fasta with:
- dataset: bpRNA-1m
- mock_mode: true
```

**Expected Response**: Should complete within 10 seconds and return:
- status: "success"
- secondary structure predictions
- output directory with .ct files

## Error Handling Tests

### Prompt 8: Invalid File Path
```
Try to use extract_rna_embeddings with input_file='/nonexistent/file.txt'
```

**Expected Response**: Should return:
- status: "error"
- error: "File not found: [Errno 2] No such file or directory: '/nonexistent/file.txt'"

### Prompt 9: Invalid Parameters
```
Use predict_mrl with an empty input_file parameter.
```

**Expected Response**: Should return structured error message about missing required parameters.

## Submit API Tests (Long-Running Operations)

### Prompt 10: Submit Secondary Structure Job
```
Use submit_secondary_structure_prediction to submit a job with:
- input_file: examples/data/ss_prediction/bpRNA-1m_testseqs.fasta
- dataset: bpRNA-1m
- mock_mode: false
- job_name: test_ss_prediction
```

**Expected Response**: Should return:
- status: "submitted"
- job_id: [unique identifier]
- message about using get_job_status

### Prompt 11: Check Job Status
```
Use get_job_status with the job_id from the previous submit operation.
```

**Expected Response**: Should return job information with:
- job_id
- status: "pending", "running", "completed", or "failed"
- submitted_at timestamp
- progress information

### Prompt 12: Get Job Results (when completed)
```
When the job from Prompt 10 is completed, use get_job_result with the job_id.
```

**Expected Response**: Should return:
- status: "success"
- result: actual prediction results
- output files information

### Prompt 13: View Job Logs
```
Use get_job_log with the job_id from Prompt 10 to show the last 20 lines.
```

**Expected Response**: Should return:
- job log lines
- total line count

### Prompt 14: List All Jobs
```
Use list_jobs to show all submitted jobs with their current status.
```

**Expected Response**: Should return list of jobs with:
- job IDs
- job names
- status
- submission times

### Prompt 15: Cancel a Job (if applicable)
```
If there's a long-running job, use cancel_job with its job_id.
```

**Expected Response**: Should return success or error message.

## Batch Processing Tests

### Prompt 16: Batch RNA Embeddings
```
Use submit_batch_rna_embeddings to process these files:
- input_files: [examples/data/test_seqs.txt]
- embedding_type: cls
- mock_mode: true
- job_name: test_batch_embeddings
```

**Expected Response**: Should return batch job_id for tracking.

### Prompt 17: Batch MRL Prediction
```
Use submit_batch_mrl_prediction with:
- input_files: [examples/data/MRL_data/seqs.fasta]
- mock_mode: true
- job_name: test_batch_mrl
```

**Expected Response**: Should return batch job_id for tracking.

### Prompt 18: Check Batch Results
```
When the batch job from Prompt 16 completes, use get_job_result to see all results.
```

**Expected Response**: Should show results for all processed files in the batch.

## End-to-End Workflow Tests

### Prompt 19: Full RNA Analysis Workflow
```
I want to perform a complete RNA analysis workflow:
1. First, show me available example files
2. Extract CLS embeddings from examples/data/test_seqs.txt
3. Predict 3D closeness for the same sequences
4. Predict secondary structure for examples/data/ss_prediction/bpRNA-1m_testseqs.fasta
5. Summarize all the results

Use mock_mode=true for all operations to ensure fast execution.
```

**Expected Response**: Should execute all steps sequentially and provide a summary.

### Prompt 20: Conditional Processing
```
Check the size of examples/data/ss_prediction/bpRNA-1m_testseqs.fasta. If it's larger than 1KB, submit it for background processing using submit_secondary_structure_prediction. If it's smaller, process it directly with predict_secondary_structure.
```

**Expected Response**: Should check file size and choose appropriate processing method.

### Prompt 21: Error Recovery Workflow
```
Try to submit a secondary structure prediction job with an invalid file path. When it fails, show me the error log and suggest what might be wrong.
```

**Expected Response**: Should handle the error gracefully and provide helpful diagnostic information.

## Performance Tests

### Prompt 22: Multiple Sync Operations
```
Perform these operations in sequence and time each one:
1. extract_rna_embeddings with examples/data/test_seqs.txt
2. predict_mrl with examples/data/MRL_data/seqs.fasta
3. predict_3d_closeness with examples/data/test_seqs.txt

All with mock_mode=true. Report the execution time for each.
```

**Expected Response**: Each operation should complete within expected timeframes (5-10 seconds).

### Prompt 23: Job Queue Management
```
1. Submit 3 different secondary structure prediction jobs
2. List all jobs to see their status
3. Cancel one of the pending jobs
4. Show updated job list
```

**Expected Response**: Should demonstrate proper job queue management.

## Cleanup Tests

### Prompt 24: Job Cleanup
```
Use cleanup_old_jobs with days=0 to clean up all completed jobs, then list jobs to confirm cleanup.
```

**Expected Response**: Should show number of jobs cleaned up and empty job list.

## Integration Verification

### Prompt 25: Tool Availability Check
```
Verify that all 17 expected tools are available and working:
1. Use get_tool_info to list all tool categories
2. Test at least one tool from each category
3. Confirm all tools respond without import errors
```

**Expected Response**: Should confirm all tools are accessible and functional.

---

## Test Result Template

For each test prompt, record:

| Test | Status | Response Time | Notes |
|------|--------|---------------|--------|
| Prompt 1 | ✅ Pass / ❌ Fail | X.Xs | Any issues or observations |
| ... | ... | ... | ... |

## Success Criteria

- [ ] All tool discovery prompts work correctly
- [ ] All sync tools execute and return results < 30 seconds
- [ ] All error handling returns structured error messages
- [ ] Submit API workflow (submit → status → result → log) works end-to-end
- [ ] Batch processing handles multiple files correctly
- [ ] Job management tools work (list, cancel, cleanup)
- [ ] End-to-end workflows execute successfully
- [ ] No import or module errors occur
- [ ] All 17 tools are accessible and functional