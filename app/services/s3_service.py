import boto3
from botocore.exceptions import ClientError
from typing import Optional
import logging
from app.config import settings

logger = logging.getLogger(__name__)


class S3Service:
    def __init__(self):
        self.s3_client = boto3.client(
            's3',
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key,
            region_name=settings.s3_region
        )
        self.bucket_name = settings.s3_bucket_name
    
    async def upload_file(self, file_data: bytes, key: str, content_type: str = "video/mp4") -> Optional[str]:
        """Upload file to S3 and return URL"""
        try:
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=file_data,
                ContentType=content_type
            )
            url = f"{settings.s3_endpoint_url}/{self.bucket_name}/{key}"
            return url
        except ClientError as e:
            logger.error(f"Failed to upload file to S3: {e}")
            return None
    
    async def delete_file(self, key: str) -> bool:
        """Delete file from S3"""
        try:
            self.s3_client.delete_object(Bucket=self.bucket_name, Key=key)
            return True
        except ClientError as e:
            logger.error(f"Failed to delete file from S3: {e}")
            return False
    
    def generate_key(self, shift_id: int, user_id: int, is_start: bool, file_id: str) -> str:
        """Generate S3 key for video file"""
        prefix = "start" if is_start else "end"
        return f"shifts/{shift_id}/{user_id}/{prefix}_{file_id}.mp4"