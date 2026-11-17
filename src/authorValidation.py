from steem import Steem
import math
import configparser
from datetime import datetime
import requests
import json
import logging
import time

import utils
from steemHelpers import initialize_steem_with_retry

# Create a ConfigParser object
config = configparser.ConfigParser()

# Read the config.ini file
config.read('config/config.ini')

# Suppress noisy steem-python library logging
logging.getLogger('steem.http_client').setLevel(logging.CRITICAL)
logging.getLogger('steem.steemd').setLevel(logging.CRITICAL)
logging.getLogger('urllib3.connectionpool').setLevel(logging.CRITICAL)
logger = logging.getLogger(__name__)

### rep_log10 is straight from here - https://developers.steem.io/tutorials-python/account_reputation
def rep_log10(rep):
    """Convert raw steemd rep into a UI-ready value centered at 25."""
    def log10(string):
        leading_digits = int(string[0:4])
        log = math.log10(leading_digits) + 0.00000001
        num = len(string) - 1
        return num + (log - int(log))

    rep = str(rep)
    if rep == "0":
        return 25

    sign = -1 if rep[0] == '-' else 1
    if sign < 0:
        rep = rep[1:]

    out = log10(rep)
    out = max(out - 9, 0) * sign  # @ -9, $1 earned is approx magnitude 1
    out = (out * 9) + 25          # 9 points per magnitude. center at 25
    return round(out, 2)

def _readAccountListFile(filePath):
    """
    Read a private account list file (one account per line) into a set.

    Args:
        filePath (str): Path to the account list file. Empty/None disables it.

    Returns:
        set: Set of account names. Returns an empty set if the file is missing
             or cannot be read.
    """
    if not filePath:
        return set()

    try:
        with open(filePath, 'r') as f:
            # Read lines, strip whitespace from each, and filter out empty lines
            return {line.strip() for line in f if line.strip()}
    except FileNotFoundError:
        logger.debug(f"Account list file not found: {filePath}")
        return set()
    except OSError as e:
        logger.error(f"Error reading account list file {filePath}: {e}")
        return set()


def _isOnRegistryAccountList(account, registryAccount, follow_type, steem_instance=None):
    """
    Check whether an account appears on a public registry account's list.

    Args:
        account (str): The account to check.
        registryAccount (str): The registry account whose list is consulted.
        follow_type (str): 'blog' for followed accounts, 'ignore' for muted accounts.
        steem_instance: Optional pre-initialized Steem instance.

    Returns:
        bool: True if the account is on the requested registry list.
    """
    s = steem_instance or initialize_steem_with_retry(node_api=config.get('STEEM', 'STEEM_API'))
    if not s:
        return False

    if not registryAccount:
        registryAccount = config.get('CONTENT', 'REGISTRY_ACCOUNT')

    max_retries = 3
    for attempt in range(max_retries):
        try:
            listed = s.get_following(registryAccount, account, follow_type, 1)
            if len(listed) > 0 and listed[0]['following'] == account:
                return True
            return False
        except Exception as e:
            if attempt < max_retries - 1:
                time.sleep(2)
                continue
            logger.error(f"Error checking registry '{follow_type}' list for {account}: {e}")
            return False

    return False


def isBlacklisted(account, steem_instance=None, registryAccount=None):
    # Private blacklist (local file, one account per line)
    blackListFile = config.get('CONTENT', 'AUTHOR_BLACKLIST_FILE', fallback='')
    if account in _readAccountListFile(blackListFile):
        return True

    # Public blacklist (muted accounts on the registry account)
    blacklistMutedEnabled = config.getboolean('CONTENT', 'BLACKLIST_MUTED_ENABLED', fallback=True)
    if not blacklistMutedEnabled:
        return False

    return _isOnRegistryAccountList(account, registryAccount, 'ignore', steem_instance)


def isAuthorWhitelisted(account, steem_instance=None, registryAccount=None):
    # Private whitelist (local file, one account per line)
    whiteListFile = config.get('CONTENT', 'AUTHOR_WHITELIST_FILE', fallback='')
    if account in _readAccountListFile(whiteListFile):
        return True

    # Public whitelist (followed accounts on the registry account)
    whitelistFollowedEnabled = config.getboolean('CONTENT', 'WHITELIST_FOLLOWED_ENABLED', fallback=False)
    if whitelistFollowedEnabled:
        return _isOnRegistryAccountList(account, registryAccount, 'blog', steem_instance)

    return False

def isAuthorScreened(comment, included_posts=None, steem_instance=None):
    s = steem_instance or initialize_steem_with_retry(node_api=config.get('STEEM', 'STEEM_API'))
    if not s:
        return True # Screen if we can't connect

    if included_posts is not None:
        max_posts = config.getint('AUTHOR', 'MAX_INCLUDED_POSTS_PER_AUTHOR', fallback=1)

        # DEBUG: Temporary logging for testing
        all_counts = {}
        for p in included_posts:
            all_counts[p['author']] = all_counts.get(p['author'], 0) + 1
        print(f"DEBUG: All included author counts: {all_counts}")
        print(f"DEBUG: Current author '{comment['author']}' count: {all_counts.get(comment['author'], 0)}")

        # Iterate through included_posts to count how many posts this author has
        current_count = sum(1 for p in included_posts if p['author'] == comment['author'])
        if current_count >= max_posts:
            logger.debug(f"isAuthorScreened({comment['author']}) -> max posts reached ({current_count} >= {max_posts}): True")
            return True

    if ( isBlacklisted(comment['author'], steem_instance=s) ):
        logger.debug(f"isAuthorScreened({comment['author']}) -> isBlacklisted: True")
        return True
    
    if ( isAuthorWhitelisted(comment['author'], steem_instance=s) ):
        logger.debug(f"isAuthorScreened({comment['author']}) -> isAuthorWhitelisted: True")
        return False
    
    if isHiveActivityTooRecent(comment['author']):
        logger.debug(f"isAuthorScreened({comment['author']}) -> isHiveActivityTooRecent: True")
        return True

    if isBlurtActivityTooRecent(comment['author']):
        logger.debug(f"isAuthorScreened({comment['author']}) -> isBlurtActivityTooRecent: True")
        return True

    # Optimization: Fetch Follower Count ONCE
    follower_count = 0
    try:
        follower_count = s.get_follow_count(comment['author'])['follower_count']
    except Exception as e:
        logger.error(f"Error fetching follower count for {comment['author']}: {e}")
        # If we can't get follower count, we might default to screening or retrying. 
        # For now, let's assume 0 to be safe/strict.
        follower_count = 0

    if isFollowerCountTooLow(comment['author'], steem_instance=s, cached_count=follower_count):
        logger.debug(f"isAuthorScreened({comment['author']}) -> isFollowerCountTooLow: True")
        return True

    accountInfo = None
    max_retries = 3
    for attempt in range(max_retries):
        try:
            accountInfo = s.get_account(comment['author'])
            break
        except Exception as e:
            if attempt < max_retries - 1:
                time.sleep(2)
                continue
            logger.error(f"Error fetching account info for {comment['author']}: {e}")
            return False

    if isInactive(accountInfo, steem_instance=s) :
        logger.debug(f"isAuthorScreened({comment['author']}) -> isInactive: True")
        return True
        
    if isRepTooLow(accountInfo['reputation']) :
        logger.debug(f"isAuthorScreened({comment['author']}) -> isRepTooLow: True")
        return True
    
    if isMonthlyFollowersTooLow(accountInfo, comment, steem_instance=s, cached_count=follower_count):
        logger.debug(f"isAuthorScreened({comment['author']}) -> isMonthlyFollowersTooLow: True")
        return True
    
    if isAdjustedMonthlyFollowersTooLow ( accountInfo, comment, steem_instance=s, cached_count=follower_count):
        logger.debug(f"isAuthorScreened({comment['author']}) -> isAdjustedMonthlyFollowersTooLow: True")
        return True

    median_rep = getMedianFollowerRep(comment['author'], steem_instance=s)
    if median_rep is not None and median_rep < config.getint('AUTHOR', 'MIN_FOLLOWER_MEDIAN_REP'):
        logger.debug(f"isAuthorScreened({comment['author']}) -> median follower rep {median_rep} < MIN_FOLLOWER_MEDIAN_REP {config.getint('AUTHOR', 'MIN_FOLLOWER_MEDIAN_REP')}: True")
        return True
        
    return False

def isAuthorPostLimitReached(comment, included_posts=None):
    """
    Check if an author has reached the maximum number of included posts.
    This is a standalone function that only checks the post limit constraint,
    separate from other author screening rules.
    
    Args:
        comment: Dictionary containing post information with 'author' key
        included_posts: List of already included posts to check against
        
    Returns:
        bool: True if the author has reached the post limit, False otherwise
    """
    if included_posts is None:
        return False
        
    max_posts = config.getint('AUTHOR', 'MAX_INCLUDED_POSTS_PER_AUTHOR', fallback=1)
    
    # Count how many posts this author already has in the included list
    current_count = sum(1 for p in included_posts if p['author'] == comment['author'])
    
    if current_count >= max_posts:
        logger.debug(f"isAuthorPostLimitReached({comment['author']}) -> max posts reached ({current_count} >= {max_posts}): True")
        return True
    
    return False

def isRepTooLow(reputation):
    return rep_log10(reputation) < config.getint('AUTHOR','MIN_REPUTATION')

def isFollowerCountTooLow(commentAuthor, steem_instance=None, cached_count=None):
    if cached_count is not None:
        followerCount = cached_count
    else:
        s = steem_instance or initialize_steem_with_retry(node_api=config.get('STEEM', 'STEEM_API'))
        if not s:
            return False
        max_retries = 3
        for attempt in range(max_retries):
            try:
                followerCount = s.get_follow_count(commentAuthor).get('follower_count', 0)
                break
            except Exception as e:
                if attempt < max_retries - 1:
                    time.sleep(2)
                    continue
                logger.error(f"Error checking follower count for {commentAuthor}: {e}")
                return False
                
    return followerCount < config.getint('AUTHOR','MIN_FOLLOWERS')

def followersPerMonth(accountInfo, comment, steem_instance=None, cached_count=None):
    if cached_count is not None:
        followerCount = cached_count
    else:
        s = steem_instance or initialize_steem_with_retry(node_api=config.get('STEEM', 'STEEM_API'))
        if not s:
            return float('inf')
        followerCount = 0
        max_retries = 3
        for attempt in range(max_retries):
            try:
                followerCount = s.get_follow_count(comment['author'])['follower_count']
                break
            except Exception as e:
                if attempt < max_retries - 1:
                    time.sleep(2)
                    continue
                logger.error(f"Error getting follower count in followersPerMonth for {comment['author']}: {e}")
                return float('inf')

    accountCreated = datetime.strptime(accountInfo['created'], '%Y-%m-%dT%H:%M:%S')
    now = datetime.now()
    if accountCreated > now:
        raise ValueError("Account creation date is in the future")
    age = now - accountCreated
    return 30.44 * followerCount / age.days

import math

def adjustedFollowersPerMonth(accountInfo, comment, halfLife=365.25 * 1, steem_instance=None, cached_count=None):
    if cached_count is not None:
        followerCount = cached_count
    else:
        s = steem_instance or initialize_steem_with_retry(node_api=config.get('STEEM', 'STEEM_API'))
        if not s:
            return float('inf')
        followerCount = 0
        max_retries = 3
        for attempt in range(max_retries):
            try:
                followerCount = s.get_follow_count(comment['author'])['follower_count']
                break
            except Exception as e:
                if attempt < max_retries - 1:
                    time.sleep(2)
                    continue
                logger.error(f"Error getting follower count in adjustedFollowersPerMonth for {comment['author']}: {e}")
                return float('inf')

    accountCreated = datetime.strptime(accountInfo['created'], '%Y-%m-%dT%H:%M:%S')
    now = datetime.now()
    if accountCreated > now:
        raise ValueError("Account creation date is in the future")
    age = now - accountCreated
    adjustedAgeInDays = max(1, age.days - halfLife ) ### Give away 1 halflife cycle before followers stop dropping.

    # The half-life formula is N(t) = N0 * (1/2)^(t/T), where:
    # N(t) is the quantity remaining after time t
    # N0 is the initial quantity (followerCount)
    # t is the time elapsed (age of the account in days)
    # T is the half-life period (in days)
    exponent = adjustedAgeInDays / halfLife
    adjustedFollowerCount = followerCount * (0.5 ** exponent)

    if age.days > 0:
        adjustedFollowersPerMonth = 30.44 * adjustedFollowerCount / age.days
    else:
        # Avoid division by zero for accounts less than a day old.
        adjustedFollowersPerMonth = 0.0

    logger.debug(f"adjustedFollowersPerMonth({comment['author']}) -> followerCount: {followerCount}, age (days): {age.days}, halfLife (days): {halfLife}, adjustedFollowerCount: {adjustedFollowerCount:.2f}, adjustedFollowersPerMonth: {adjustedFollowersPerMonth:.2f}")
    return adjustedFollowersPerMonth

def isMonthlyFollowersTooLow (accountInfo, comment, steem_instance=None, cached_count=None):
    return followersPerMonth(accountInfo, comment, steem_instance=steem_instance, cached_count=cached_count) < config.getint('AUTHOR','MIN_FOLLOWERS_PER_MONTH')

def isAdjustedMonthlyFollowersTooLow (accountInfo, comment, steem_instance=None, cached_count=None):
    halfLife = config.getint('AUTHOR','FOLLOWER_HALFLIFE_YEARS')
    if ( halfLife ):
        return \
            adjustedFollowersPerMonth(accountInfo, comment, halfLife * 365.25, steem_instance=steem_instance, cached_count=cached_count) < \
                config.getint('AUTHOR','MIN_ADJUSTED_FOLLOWERS_PER_MONTH')
    else:
        return \
            adjustedFollowersPerMonth(accountInfo, comment, steem_instance=steem_instance, cached_count=cached_count) < \
                config.getint('AUTHOR','MIN_ADJUSTED_FOLLOWERS_PER_MONTH')

def isActiveFollowerCountTooLow(accountName, steem_instance=None):
    """
    Checks if an account has too few recently active followers.
    This function is optimized to terminate as soon as the threshold is met.

    Args:
        accountName (str): The account name whose followers are to be checked.
        steem_instance (Steem, optional): An existing Steem instance to reuse. Defaults to None.

    Returns:
        bool: True if the active follower count is too low or an error occurs.
              False if the account has enough active followers.
    """
    try:
        max_inactivity_days = config.getint('AUTHOR', 'MAX_FOLLOWER_INACTIVITY_DAYS')
        min_followers_needed = config.getint('AUTHOR', 'MIN_ACTIVE_FOLLOWERS')
        
        s = steem_instance or initialize_steem_with_retry(node_api=config.get('STEEM', 'STEEM_API'))
        if not s:
            return True
            
        followers_data = getAllFollowers(accountName, steem_instance=s)
        
        # Extract follower names for batch processing
        follower_names = [entry['follower'] for entry in followers_data]
        active_followers_found = 0
        batch_size = 1000

        # Process in batches to reduce API calls
        for i in range(0, len(follower_names), batch_size):
            batch = follower_names[i:i + batch_size]
            try:
                # Fetch account data for the whole batch in one RPC call
                accounts_data = s.get_accounts(batch)
                
                for account_data in accounts_data:
                    # Calculate inactivity using the fetched data
                    lastPost = account_data.get('last_post', '1970-01-01T00:00:00')
                    lastVote = account_data.get('last_vote_time', '1970-01-01T00:00:00')

                    lastPostTime = datetime.strptime(lastPost, '%Y-%m-%dT%H:%M:%S')
                    lastVoteTime = datetime.strptime(lastVote, '%Y-%m-%dT%H:%M:%S')
                    mostRecentActivity = max(lastPostTime, lastVoteTime)
                    today = datetime.now()
                    days_inactive = (today - mostRecentActivity).days

                    if days_inactive <= max_inactivity_days:
                        active_followers_found += 1
                        if active_followers_found >= min_followers_needed:
                            # Success: enough active followers found. Count is NOT too low.
                            logger.debug(f"isActiveFollowerCountTooLow({accountName}) -> has_enough_active_followers: True. Result (is_too_low): False")
                            return False
            except Exception as e:
                logger.warning(f"Error checking batch of followers for {accountName}: {e}")
                continue
        
        # If the loop completes without reaching the threshold, the count is too low.
        has_enough = active_followers_found >= min_followers_needed
        is_too_low = not has_enough
        logger.debug(f"isActiveFollowerCountTooLow({accountName}) -> has_enough_active_followers: {has_enough}. Result (is_too_low): {is_too_low}")
        return is_too_low

    except Exception as e:
        # This catches errors from config.getint, getAllFollowers, etc.
        logger.error(f"Error during active follower check for {accountName}: {e}")
        logger.debug(f"isActiveFollowerCountTooLow({accountName}) -> Exception occurred. Returning True.")
        return True # Fail safe: if we can't check, screen the author (i.e., count is "too low").

def isInactive(accountInfo, steem_instance=None):
    lastPost = accountInfo['last_post']
    lastVote = accountInfo['last_vote_time']

    # Handle datetime objects vs strings - Steem API returns datetime objects
    if isinstance(lastPost, str):
        lastPostTime = datetime.strptime(lastPost, '%Y-%m-%dT%H:%M:%S')
    else:
        lastPostTime = lastPost
        
    if isinstance(lastVote, str):
        lastVoteTime = datetime.strptime(lastVote, '%Y-%m-%dT%H:%M:%S')
    else:
        lastVoteTime = lastVote
        
    mostRecentActivity = max(lastPostTime, lastVoteTime)
    today = datetime.now()
    days = (today - mostRecentActivity).days
    
    return days > config.getint('AUTHOR','MAX_INACTIVITY_DAYS')

def inactiveDays(accountName, steem_instance=None):
    s = steem_instance or initialize_steem_with_retry(node_api=config.get('STEEM', 'STEEM_API'))
    if not s:
        return 0
    max_retries = 3
    for attempt in range(max_retries):
        try:
            account_data = s.get_account(accountName)
            lastPost = account_data['last_post']
            lastVote = account_data['last_vote_time']

            # Handle datetime objects vs strings - Steem API returns datetime objects
            if isinstance(lastPost, str):
                lastPostTime = datetime.strptime(lastPost, '%Y-%m-%dT%H:%M:%S')
            else:
                lastPostTime = lastPost
                
            if isinstance(lastVote, str):
                lastVoteTime = datetime.strptime(lastVote, '%Y-%m-%dT%H:%M:%S')
            else:
                lastVoteTime = lastVote
                
            mostRecentActivity = max(lastPostTime, lastVoteTime)
            today = datetime.now()
            return (today - mostRecentActivity).days
        except Exception as e:
            if attempt < max_retries - 1:
                time.sleep(2)
                continue
            logger.error(f"Error checking inactivity for {accountName}: {e}")
            return 0

def getAllFollowers(account, account_type='blog', steem_instance=None):
   """
   Retrieve all followers for a specific account.
   
   Args:
       account (str): The account name to get followers for
       account_type (str): The type of account (default: 'blog')
       
   Returns:
       list: A list of all follower data
   """
   s = steem_instance or initialize_steem_with_retry(node_api=config.get('STEEM', 'STEEM_API'))
   if not s:
       return []
       
   all_followers = []
   batch_size = 1000
   last_account = ''
   
   while True:
       # Get the next batch of followers
       followers_batch = []
       batch_success = False
       max_retries = 5
       for attempt in range(max_retries):
           try:
               followers_batch = s.get_followers(account, last_account, account_type, batch_size)
               batch_success = True
               break
           except Exception as e:
               if attempt < max_retries - 1:
                   sleep_time = 2 * (attempt + 1)
                   logger.warning(f"Error fetching followers batch (Attempt {attempt+1}/{max_retries}): {e}. Retrying in {sleep_time}s...")
                   time.sleep(sleep_time)
                   continue
               logger.error(f"Error fetching followers batch for {account}: {e}")
       
       if not batch_success:
           break
       
       # If we got no results or just the last one repeated, we're done
       if not followers_batch or (len(followers_batch) == 1 and followers_batch[0]['follower'] == last_account):
           break
           
       # Add the followers to our result list (skip the first one if it's the last from previous batch)
       if last_account and followers_batch[0]['follower'] == last_account:
           all_followers.extend(followers_batch[1:])
       else:
           all_followers.extend(followers_batch)
           
       # Update the last account for the next query
       last_account = followers_batch[-1]['follower']
       
       # If we got fewer than the batch size, we've reached the end
       if len(followers_batch) < batch_size:
           break
   
   return all_followers

def getMedianFollowerRep(author, steem_instance=None):
   """
   Calculate the median reputation from a list of follower data.
   
   Args:
       followers_data (list): List of follower data dictionaries
       
   Returns:
       float: The median reputation value
   """
   followersData = getAllFollowers(author, steem_instance=steem_instance)
   
   # Extract reputation values from the data (already normalized by the Steem API)
   reputations = [float(follower['reputation']) for follower in followersData]
   
   # Sort the reputations
   reputations.sort()
   
   # Find the middle value
   n = len(reputations)
   if n == 0:
       return None  # Return None for empty lists
   
   # If odd number of elements, return the middle one
   if n % 2 == 1:
       return reputations[n // 2]
   # If even number of elements, return the average of the two middle values
   else:
       middle1 = reputations[(n // 2) - 1]
       middle2 = reputations[n // 2]
       return (middle1 + middle2) / 2

def isHiveActivityTooRecent(account):
    inactivity = remoteInactiveDays(account, 'hive')
    if inactivity is not None:
        limit = config.getint('AUTHOR', 'MIN_HIVE_INACTIVITY_HARD', fallback=7)
        if inactivity < limit:
            return True
    return False

def isBlurtActivityTooRecent(account):
    inactivity = remoteInactiveDays(account, 'blurt')
    if inactivity is not None:
        limit = config.getint('AUTHOR', 'MIN_BLURT_INACTIVITY_HARD', fallback=7)
        if inactivity < limit:
            return True
    return False

def remoteInactiveDays(account, chain):
    """
    Calculate the number of days since the last activity for a remote account (Hive or Blurt).
    
    Args:
        account (str): The account name to query
        chain (str): The blockchain to query ('hive' or 'blurt')
        
    Returns:
        int: Number of days since last activity, or None if the activity date couldn't be retrieved
    """
    lastActivity = getLastRemoteActivityDate(account, chain)
    
    if not lastActivity:
        return None
    
    # Convert string date to datetime object
    lastActivityDt = datetime.strptime(lastActivity, "%Y-%m-%d %H:%M:%S")
    
    # Get current datetime
    now = datetime.now()
    
    # Calculate the difference in days
    daysPassed = (now - lastActivityDt).days
    
    return daysPassed

def getLastRemoteActivityDate(account, chain):
    """
    Query a remote API (Hive or Blurt) for an account and return the last activity date.
    
    Args:
        account (str): The account name to query
        chain (str): The blockchain to query ('hive' or 'blurt')
        
    Returns:
        str: The last activity date as a formatted date string, or None if the API call fails
    """
    if chain.lower() == 'hive':
        url = "https://api.hive.blog"
    elif chain.lower() == 'blurt':
        url = "https://rpc.blurt.blog"
    else:
        logger.error(f"Unsupported chain requested: {chain}")
        return None
        
    payload = {
        "jsonrpc": "2.0", 
        "method": "condenser_api.get_accounts", 
        "params": [[account]], 
        "id": 1
    }
    
    try:
        response = requests.post(url, json=payload)
        response.raise_for_status()  # Raise an exception for HTTP errors
        
        data = response.json()
        
        # Check if we got a valid response with results
        if "result" in data and data["result"] and len(data["result"]) > 0:
            account_data = data["result"][0]
            
            # Extract the last_post and last_vote_time fields
            lastPostTime = account_data.get("last_post")
            lastVoteTime = account_data.get("last_vote_time")
            
            # Convert string dates to datetime objects
            lastPostTime = datetime.fromisoformat(lastPostTime.replace("Z", "+00:00")) if lastPostTime else None
            lastVoteTime = datetime.fromisoformat(lastVoteTime.replace("Z", "+00:00")) if lastVoteTime else None
            
            # Find the most recent date
            if lastPostTime and lastVoteTime:
                lastActivityTime = max(lastPostTime, lastVoteTime)
            elif lastPostTime:
                lastActivityTime = lastPostTime
            elif lastVoteTime:
                lastActivityTime = lastVoteTime
            else:
                return None
                
            return lastActivityTime.strftime("%Y-%m-%d %H:%M:%S")
        else:
            return None
            
    except requests.exceptions.RequestException as e:
        logger.error(f"Error querying {chain} API: {e}")
        return None
    except (json.JSONDecodeError, KeyError, ValueError) as e:
        logger.error(f"Error processing {chain} response: {e}")
        return None