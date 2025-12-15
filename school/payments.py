import requests
import base64
from datetime import datetime
from django.conf import settings
import logging

logger = logging.getLogger(__name__)

class DarajaAPI:
    """
    Safaricom Daraja API Integration for M-Pesa STK Push
    """
    
    def __init__(self):
        self.consumer_key = settings.DARAJA_CONSUMER_KEY
        self.consumer_secret = settings.DARAJA_CONSUMER_SECRET
        self.shortcode = settings.DARAJA_SHORTCODE
        self.passkey = settings.DARAJA_PASSKEY
        self.callback_url = settings.DARAJA_CALLBACK_URL
        self.environment = settings.DARAJA_ENVIRONMENT
        
        # Set API URLs based on environment
        if self.environment == 'sandbox':
            self.base_url = 'https://sandbox.safaricom.co.ke'
        else:
            self.base_url = 'https://api.safaricom.co.ke'
        
        self.oauth_url = f'{self.base_url}/oauth/v1/generate?grant_type=client_credentials'
        self.stk_push_url = f'{self.base_url}/mpesa/stkpush/v1/processrequest'
    
    def get_access_token(self):
        """
        Get OAuth access token from Daraja API
        """
        try:
            # Create basic auth credentials
            credentials = f"{self.consumer_key}:{self.consumer_secret}"
            encoded_credentials = base64.b64encode(credentials.encode()).decode()
            
            headers = {
                'Authorization': f'Basic {encoded_credentials}'
            }
            
            response = requests.get(self.oauth_url, headers=headers)
            response.raise_for_status()
            
            result = response.json()
            access_token = result.get('access_token')
            
            if not access_token:
                logger.error("No access token in response")
                return None
            
            logger.info("Successfully obtained access token")
            return access_token
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Error getting access token: {str(e)}")
            return None
    
    def generate_password(self, timestamp):
        """
        Generate password for STK push
        Password = Base64(Shortcode + Passkey + Timestamp)
        """
        data_to_encode = f"{self.shortcode}{self.passkey}{timestamp}"
        encoded = base64.b64encode(data_to_encode.encode()).decode()
        return encoded
    
    def initiate_stk_push(self, phone_number, amount, account_reference, transaction_desc):
        """
        Initiate STK Push to customer's phone
        
        Args:
            phone_number: Customer phone number (format: 254712345678)
            amount: Amount to be paid
            account_reference: Reference for the transaction
            transaction_desc: Description of the transaction
        
        Returns:
            dict: Response from Daraja API or None if error
        """
        try:
            # Quick config validation to avoid opaque 400 errors from Daraja
            if not self.passkey:
                logger.error("DARAJA_PASSKEY is missing. Set DAR_PASSKEY in your environment (LNM passkey for the shortcode).")
                return {
                    'success': False,
                    'message': 'Missing DARAJA_PASSKEY. Please set DAR_PASSKEY to your Lipa na M-Pesa passkey.'
                }

            # Get access token
            access_token = self.get_access_token()
            if not access_token:
                return {
                    'success': False,
                    'message': 'Failed to obtain access token'
                }
            
            # Generate timestamp and password
            timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
            password = self.generate_password(timestamp)
            
            # Ensure phone number is in correct format
            if phone_number.startswith('0'):
                phone_number = '254' + phone_number[1:]
            elif phone_number.startswith('+'):
                phone_number = phone_number[1:]
            elif not phone_number.startswith('254'):
                phone_number = '254' + phone_number
            
            # Sanitize and truncate parameters (Daraja limits)
            # Remove special characters and ensure non-empty
            account_ref = ''.join(c for c in (account_reference or 'Payment') if c.isalnum() or c in ' -_')[:12] or 'Payment'
            trans_desc = ''.join(c for c in (transaction_desc or 'Payment') if c.isalnum() or c in ' -_')[:13] or 'Payment'
            
            # Prepare request payload
            payload = {
                'BusinessShortCode': self.shortcode,
                'Password': password,
                'Timestamp': timestamp,
                'TransactionType': 'CustomerPayBillOnline',
                'Amount': int(amount),  # Must be integer
                'PartyA': phone_number,
                'PartyB': self.shortcode,
                'PhoneNumber': phone_number,
                'CallBackURL': self.callback_url,
                'AccountReference': account_ref,
                'TransactionDesc': trans_desc
            }
            
            headers = {
                'Authorization': f'Bearer {access_token}',
                'Content-Type': 'application/json'
            }
            
            logger.info(f"Initiating STK push for phone: {phone_number}, amount: {amount}")
            
            response = requests.post(self.stk_push_url, json=payload, headers=headers)

            # If Daraja returns 4xx/5xx, capture the body so the user sees the real cause
            try:
                response.raise_for_status()
            except requests.exceptions.HTTPError as e:
                body_text = ''
                body_json = None
                try:
                    body_json = response.json()
                    body_text = (
                        body_json.get('errorMessage')
                        or body_json.get('errorCode')
                        or body_json.get('ResponseDescription')
                        or str(body_json)
                    )
                except Exception:
                    body_text = response.text

                logger.error(f"STK push HTTP error {response.status_code}: {body_text}")
                return {
                    'success': False,
                    'message': f"HTTP {response.status_code}: {body_text or str(e)}",
                    'status_code': response.status_code,
                    'details': body_json or body_text,
                }
            
            result = response.json()
            
            # Check if request was successful
            if result.get('ResponseCode') == '0':
                logger.info(f"STK push initiated successfully: {result}")
                return {
                    'success': True,
                    'message': result.get('CustomerMessage', 'STK push sent successfully'),
                    'checkout_request_id': result.get('CheckoutRequestID'),
                    'merchant_request_id': result.get('MerchantRequestID')
                }
            else:
                logger.error(f"STK push failed: {result}")
                return {
                    'success': False,
                    'message': result.get('ResponseDescription', 'Failed to initiate payment'),
                    'error_code': result.get('ResponseCode')
                }
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Error initiating STK push: {str(e)}")
            return {
                'success': False,
                'message': f'Network error: {str(e)}'
            }
        except Exception as e:
            logger.error(f"Unexpected error in STK push: {str(e)}")
            return {
                'success': False,
                'message': f'Unexpected error: {str(e)}'
            }
    
    def query_stk_status(self, checkout_request_id):
        """
        Query the status of an STK push transaction
        """
        try:
            access_token = self.get_access_token()
            if not access_token:
                return None
            
            timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
            password = self.generate_password(timestamp)
            
            query_url = f'{self.base_url}/mpesa/stkpushquery/v1/query'
            
            payload = {
                'BusinessShortCode': self.shortcode,
                'Password': password,
                'Timestamp': timestamp,
                'CheckoutRequestID': checkout_request_id
            }
            
            headers = {
                'Authorization': f'Bearer {access_token}',
                'Content-Type': 'application/json'
            }
            
            response = requests.post(query_url, json=payload, headers=headers)
            response.raise_for_status()
            
            return response.json()
            
        except Exception as e:
            logger.error(f"Error querying STK status: {str(e)}")
            return None