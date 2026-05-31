#!/bin/bash

BASE_URL="http://localhost:8080/api"
PYTHON_URL="http://localhost:8081"

echo "=========================================="
echo "Track Analysis Engine - API Usage Examples"
echo "=========================================="

echo ""
echo "1. Check Go service health:"
echo "   curl ${BASE_URL}/health"

echo ""
echo "2. Check Python service health:"
echo "   curl ${PYTHON_URL}/health"

echo ""
echo "3. Upload a file for analysis:"
echo "   curl -X POST -F \"file=@test_track_1km.txt\" ${BASE_URL}/upload"

echo ""
echo "4. Upload and get task ID:"
echo '   TASK_ID=$(curl -s -X POST -F "file=@test_track_1km.txt" ${BASE_URL}/upload | jq -r ".task_id")'
echo '   echo "Task ID: $TASK_ID'

echo ""
echo "5. Check task status:"
echo '   curl ${BASE_URL}/task/$TASK_ID'

echo ""
echo "6. List all tasks:"
echo "   curl ${BASE_URL}/tasks"

echo ""
echo "7. Download JSON result:"
echo '   curl -o result.json ${BASE_URL}/task/$TASK_ID/result'

echo ""
echo "8. Download analysis report:"
echo '   curl -o analysis.txt ${BASE_URL}/task/$TASK_ID/analysis'

echo ""
echo "9. Stream result (large files):"
echo '   curl ${BASE_URL}/task/$TASK_ID/stream'

echo ""
echo "10. Full workflow example:"
cat << 'EOF'
   # Generate test data
   python3 scripts/generate_test_data.py --km 1

   # Upload file
   RESPONSE=$(curl -s -X POST -F "file=@shared/uploads/test_track_1km.txt" http://localhost:8080/api/upload")
   TASK_ID=$(echo $RESPONSE | jq -r '.task_id')
   echo "Task ID: $TASK_ID"

   # Wait for processing
   sleep 5

   # Check status
   curl http://localhost:8080/api/task/$TASK_ID

   # Download results
   curl -o result_${TASK_ID}.json http://localhost:8080/api/task/${TASK_ID}/result
   curl -o analysis_${TASK_ID}.txt http://localhost:8080/api/task/${TASK_ID}/analysis
EOF

echo ""
echo "=========================================="
echo "Python service endpoints:"
echo "  POST   /task          - Receive task from Go"
echo "  GET    /task/<id>     - Get Python task status"
echo "  GET    /tasks        - List all Python tasks"
echo "  GET    /health       - Health check"
echo "  POST   /analyze      - Synchronous analysis"
echo ""
echo "Go service endpoints:"
echo "  POST   /api/upload            - Upload data file"
echo "  GET    /api/task/<id>         - Get task status"
echo "  GET    /api/tasks            - List all tasks"
echo "  POST   /api/task/callback    - Python result callback (internal)"
echo "  GET    /api/task/<id>/result  - Download JSON result"
echo "  GET    /api/task/<id>/analysis - Download report"
echo "  GET    /api/task/<id>/stream   - Stream result"
echo "  GET    /api/health             - Health check"
echo "=========================================="
