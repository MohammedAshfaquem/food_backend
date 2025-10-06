from rest_framework.response import Response
from rest_framework import status
import traceback

class GlobalExceptionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            response = self.get_response(request)
            return response
        except Exception as e:
            print("Exception caught:", str(e))
            traceback.print_exc()
            return Response({
                "success": False,
                "message": "An unexpected error occurred",
                "error": str(e),
                "status_code": 500
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
