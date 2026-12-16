import time
import base64
from aurora.amun.client.responses import (
    RegionDetail,
    get_RegionDetail_from_response,
)
from aurora.amun.client.parameters import (
    FlowParameters,
    LoadFactorBaseParameters,
)
from aurora.amun.client.utils import get_single_value_form_list
from typing import Dict, List
import requests
import logging
import os
from pathlib import Path
import json
from aurora.amun.client.utils import AmunJSONEncoder, configure_session_retry, get_v2_url


log = logging.getLogger(__name__)
AURORA_API_KEY_ENVIRONMENT_VARIABLE_NAME = "AURORA_API_KEY"
AURORA_API_BASE_URL_ENVIRONMENT_VARIABLE_NAME = "AURORA_API_BASE_URL"
AURORA_API_KEY_FILE_NAME = ".aurora-api-key"
AURORA_AMUN_PRODUCTION_ENDPOINT = "https://api.auroraer.com/amun/v1"


class APISession:
    """Internal class to hold base methods for interacting with the Aurora HTTP API"""

    def __init__(self, base_url=None, token=None):
        self.token = self._get_token(token)
        self.base_url = self._get_base_url(base_url)
        self.session = self._create_session()

    def _get_token(self, token):
        if token is not None:
            log.debug(f"Using token passed as parameter to session constructor")
            return token
        elif AURORA_API_KEY_ENVIRONMENT_VARIABLE_NAME in os.environ:
            log.debug(
                f"Using token passed found in environment variable {AURORA_API_KEY_ENVIRONMENT_VARIABLE_NAME}"
            )
            return os.environ[AURORA_API_KEY_ENVIRONMENT_VARIABLE_NAME]
        else:
            return self._load_token_from_file()

    def _get_base_url(self, base_url):
        if base_url is not None:
            log.debug(
                f"Using baseUrl {base_url} passed as parameter to session constructor"
            )
            return base_url
        elif AURORA_API_BASE_URL_ENVIRONMENT_VARIABLE_NAME in os.environ:
            base_url_override = os.environ[
                AURORA_API_BASE_URL_ENVIRONMENT_VARIABLE_NAME
            ]
            log.debug(
                f"Using base url '{base_url_override}' passed found in environment variable {AURORA_API_BASE_URL_ENVIRONMENT_VARIABLE_NAME}"
            )
            return base_url_override
        else:
            return AURORA_AMUN_PRODUCTION_ENDPOINT

    def _load_token_from_file(self):
        file = Path.joinpath(Path.home(), AURORA_API_KEY_FILE_NAME)
        log.debug(f"Looking for token in '{file}'")
        key_found = []
        if Path.exists(file):
            with open(file, "r") as reader:
                key_found = reader.readlines()
            if len(key_found) == 1:
                return key_found[0]
            else:
                raise RuntimeError(f"Could not parse key from file {file}")
        else:
            raise RuntimeError(
                f"No aurora api key file found '{file}'. Please create the text file '{AURORA_API_KEY_FILE_NAME}' file in your home directory {Path.home()} and add you api token to it."
            )

    def _create_session(self):
        log.debug(f"Creating session with token '**************{self.token[-5:]}'")
        session = session = requests.session()
        session.headers = {
            "Content-Type": "application/json",
            "Private-Token": self.token,
        }
        return session

    def _get_request(self, url, params={}, should_retry=False):
        log.debug(f"GET Request to {url}  with params {params}")

        if should_retry:
            session_to_use = configure_session_retry(self._create_session(), retries=20)
        else:
            session_to_use = self.session

        response = session_to_use.request("GET", url, params=params)
        return self._parse_as_json(response)

    def _get_bytes_request(self, url, params={}, should_retry=False, accept=None):
        """GET a binary response (e.g. an Excel file) and return its raw bytes.

        API Gateway only converts a binary Lambda response back from base64 when the request's
        Accept header matches one of its binary media types, so pass **accept** for binary content.
        """
        log.debug(f"GET (binary) Request to {url}  with params {params}")

        if should_retry:
            session_to_use = configure_session_retry(self._create_session(), retries=20)
        else:
            session_to_use = self.session

        headers = {"Accept": accept} if accept else None
        response = session_to_use.request("GET", url, params=params, headers=headers)
        self._raise_for_error_status(response)
        return response.content

    def _post_file_request(self, url, file_path, params={}):
        """POST a file as multipart/form-data. The session's JSON content type is dropped
        so that requests can set the multipart boundary itself."""
        log.debug(f"POST (multipart) Request to {url} with file '{file_path}' and params {params}")
        headers = {"Private-Token": self.token}
        with open(file_path, "rb") as file:
            files = {
                "file": (
                    os.path.basename(file_path),
                    file,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            }
            response = requests.post(url, params=params, files=files, headers=headers)
        return self._parse_as_json(response)

    def _raise_for_error_status(self, response):
        if response.status_code == 200 or response.status_code == 202:
            return
        elif response.status_code == 401:
            raise RuntimeError(
                f"You are not authorised. Please check you have set the correct api token."
            )
        elif response.status_code == 403:
            raise RuntimeError(
                f"Your token is valid but you do not have the required permissions to perform this operation."
            )
        else:
            raise RuntimeError(f"{response.status_code}  {response.text}")

    def _del_request(self, url, params={}):
        log.debug(f"DEL Request to {url}  with params {params}")

        response = self.session.request("DELETE", url, params=params)
        if response.status_code == 200:
            return
        elif response.status_code == 401:
            raise RuntimeError(
                f"You are not authorised. Please check you have set the correct api token."
            )
        else:
            raise RuntimeError(f"{response.status_code}  {response.text}")

    def _put_request(self, url, payload):
        log.debug(f"PUT Request to {url} with payload {payload}")
        response = self.session.request(
            "PUT", url, data=json.dumps(payload, cls=AmunJSONEncoder)
        )
        return self._parse_as_json(response)

    def _post_request(self, url, payload):
        log.debug(f"POST Request to {url} with payload {payload}")
        response = self.session.request(
            "POST", url, data=json.dumps(payload, cls=AmunJSONEncoder)
        )
        return self._parse_as_json(response)

    def _parse_as_json(self, response):
        if response.status_code == 200 or response.status_code == 202:
            return response.json()
        elif response.status_code == 401:
            raise RuntimeError(
                f"You are not authorised. Please check you have set the correct api token."
            )
        elif response.status_code == 403:
            raise RuntimeError(
                f"Your token is valid but you do not have the required permissions to perform this operation."
            )
        else:
            raise RuntimeError(f"{response.status_code}  {response.text}")


class AmunSession(APISession):
    """Manage access to the Amun API.

    By default the session will connect to the production Amun API endpoint. This can be overridden by passing the base_url into the constructor
    or by setting the environment variable *AURORA_API_BASE_URL*. This is for internal use only.

    The authentication token is read from the users home directory *$home/.aurora-api-key* e.g. *C:/Users/Joe Bloggs/.aurora-api-key*.
    This can be overridden by passing the token into the constructor or by setting the environment variable *AURORA_API_KEY*.


    Args:
        base_url (string, optional): Override the base url used to contact the Amun API. Defaults to None.
        token (string, optional): Overide the api authentication token used for API access. Defaults to None.
    """

    def __init__(self, base_url=None, token=None):
        super().__init__(base_url, token)

    def get_turbines(self):
        """Get the turbines available to the user.
        
        **Response example**:
        ```json
            [{
                'id': 29,
                'manufacturer': 'EWT Directwind',
                'name': 'EWT Directwind 2000/96',
                'ratedCapacity': 2,
                'rotorDiameter': 96,
                'minHubHeight': None,
                'maxHubHeight': None,
                'cutInSpeed': 3.5,
                'cutOutSpeed': 25,
                'specSource': 'https://www.thewindpower.net/turbine_en_879_ewt_directwind-2000-96.php',
                'type': 'public',
                },
                    ...
        ```
        """

        url = f"{self.base_url}/turbines"
        return self._get_request(url)

    def get_turbine_by_name(self, turbine_name):
        """
        Get turbine information by name.

        Returns:
            A dictionary with the turbine information. If not found, raises an error.
        
         **Response example**:
        ```json
            {
                'id': 29,
                'manufacturer': 'EWT Directwind',
                'name': 'EWT Directwind 2000/96',
                'ratedCapacity': 2,
                'rotorDiameter': 96,
                'minHubHeight': None,
                'maxHubHeight': None,
                'cutInSpeed': 3.5,
                'cutOutSpeed': 25,
                'specSource': 'https://www.thewindpower.net/turbine_en_879_ewt_directwind-2000-96.php',
                'type': 'public',
            }
        ```
        
        """
        turbines = self.get_turbines()

        return get_single_value_form_list(
            filter_function=lambda x: x["name"] == turbine_name,
            results_list=turbines,
            error=f"with name '{turbine_name}'",
        )
    
    def get_power_curve(self, turbine_id):
        """
        Get the power curve for a turbine.

        Args:
            turbine_id (int): The id of the turbine. To get ID (with additional info), refer to `AmunSession.get_turbines`
                or `AmunSession.get_turbine_by_name`
        
        Returns:
            List of dictionaries with these fields:
            - `speed` - wind speed in m/s
            - `power` - generated power in kW
        """
        url = f"{self.base_url}/turbines/{turbine_id}/powerCurve"
        return self._get_request(url)

    def get_region_details(
        self, latitude: float, longitude: float
    ) -> List[RegionDetail]:
        """Get a list of supported regions for a given point.

        Args:
            latitude (float): latitude of the point to lookup.
            longitude (float): longitude

        Returns:
            List[RegionDetail]: A list of all the supported regions for the point.
        """

        url = f"{self.base_url}/regions/details"
        params = {"lon": longitude, "lat": latitude}
        region_details = self._get_request(url, params)
        return list(
            map(lambda resp: get_RegionDetail_from_response(resp), region_details)
        )

    def get_scenarios(self, region):
        """Get the scenarios that are available for the specified region. The regions for a given location
           to use can be found be using `.AmunSession.get_region_details`

        Args:
            region (str): The code for the region to lookup scenarios for.

        Returns:
            List of Scenario details.

        **Response example**:

        ```json
                [{
                    'id': 3,
                    'name': '2019 Smart Power Scenario',
                    'description': 'To examine the impact of a smarter power system with more flexible capacity and demand',
                    'region': 'gbr',
                    'S3uri': None,
                    'currency': 'GBP',
                    'currencyYear': 2018,
                    'hasFile': False
                },
                ...
        ```
        """
        url = f"{self.base_url}/scenarios"
        params = {"region": region}
        scenarios = self._get_request(url, params)
        return scenarios  # list(map(lambda x: scenario_from_dict(x), scenarios))
    

    def get_scenario_by_name(self, region, scenario_name):
        """
        Get a scenario by name

        Args:
            region (str): The code for the region to lookup scenarios for. Use `AmunSession.get_region_details` to get the region code for a point.
            scenario_name (str): The name of the scenario to get. Please ensure the name is spelled correctly.

        Returns:
            An object with information about the scenario. If not found, raises an error.

        **Response example**:

        ```json
            {
                'id': 3,
                'name': '2019 Smart Power Scenario',
                'description': 'To examine the impact of a smarter power system with more flexible capacity and demand',
                'region': 'gbr',
                'S3uri': None,
                'currency': 'GBP',
                'currencyYear': 2018,
                'hasFile': False
            }
        ```
        """
        scenarios = self.get_scenarios(region)
        return get_single_value_form_list(
            filter_function=lambda x: x["name"] == scenario_name
            and x["isRetired"] == False,
            results_list=scenarios,
            error=f"with name '{scenario_name}'",
        )


    def create_valuation(self, valuation):
        """
        Creates a valuation in Amun.

        Expects a dictionary of with these fields:
        - **name** (str)
        - **description** (str)
        - **longitude** (str)
        - **latitude** (str)
        - **windType** (str) - One of "era5", "merra2", "weibull", "newa", "p50scaling", "powerdensity", "averagewindspeed", "aurorawindatlas", "p50yieldscaling". Not applicable for uploaded data.
        - **scenarioId** (string) to get the id of the scenario you want to use, check `AmunSession.get_scenario_by_name` or `AmunSession.get_scenarios`
        - **turbineModelId** (int): The Id of the Turbine to use in the calculation as returned from `.AmunSession.get_turbines`.
        - **numberOfTurbines** (int): The number of turbines in the site.
        - **hubHeight** (float): Given in meters (m).
        - **obstacleHeight** (float): Given in meters (m). Defaults to 0.
        - **useReanalysisCorrection** - if True, will use regional reanalysis correction if it is available for the location
        - **usePowerCurveSmoothing** - if True, will use regional reanalysis correction if it is available for the location
        - **roughnessLength** (float, optional): Static roughness. If not given, will be derived from reanalysis data
        - **curtailmentThreshold** (float, optional): Defaults to 0
        - **lossesWake** (float, optional): The percentage to apply for wake loss. (0 <= lossesWake < 1)
        - **lossesAvailability** (float, optional): Percentage for external losses. (0 <= lossesAvailability < 1)
        - **lossesElectrical** (float, optional): Percentage for external losses. (0 <= lossesElectrical < 1)
        - **lossesTurbinePerformance** (float, optional): Percentage for external losses. (0 <= lossesTurbinePerformance < 1)
        - **lossesEnvironmental** (float, optional): Percentage for external losses. (0 <= lossesEnvironmental < 1)
        - **lossesOtherCurtailment** (float, optional): Percentage for external losses. (0 <= lossesOtherCurtailment < 1)
        - **fullHorizonMode** (bool, optional): If True, the wind output model builds production for the full forecast horizon
            instead of repeating a single typical year. Defaults to False. Not supported for historic scenarios,
            scenarios with weather years, or the uploaded generation wind types. Valuations run in this mode can download
            the additional full-horizon files with `AmunSession.get_valuation_files`.
        - **lossSource** (str, optional): "scalar" (default) uses the losses* fields above. "template" applies the
            time-varying losses from an uploaded loss file instead (requires **fullHorizonMode** = True and **lossFileId**).
            In template mode the scalar losses* fields are stored but have no effect.
        - **lossFileId** (str, optional): The id of a loss file returned by `AmunSession.upload_loss_file`.
            Only used when **lossSource** is "template".

        Additional parameters that are specific to a wind type will be required. Please look at the parameters section of SDK Reference documentation and
            see Amun SDK Examples to see how to create a valuation for your use case.
        
        Returns:
            A dictionary with the valuation information. Additionally provides a unique valuation id that should be used to run it and get results. Please see `AmunSession.get_valuation_results` for more details.
        """
        url = f"{self.base_url}/valuations"

        # Set sensible defaults if values not provided
        if valuation and "obstacleHeight" not in valuation:
            valuation["obstacleHeight"] = 0

        return self._put_request(url, valuation)


    def submit_load_factor_calculations(self, load_factor_configurations: List[Dict]) -> List[str]:
        """
        Submits a request to calculate the load factor and wind speeds for a year given
        a start time and a location.
        You can submit a lot of calculations at once and then use the tokens in response
        to check on the status of each calculation.

        See Also:
            `AmunSession.get_region_details` to get region codes and available datasets for a point

        Args:
            list of load_factor_configurations where each load_factor_configuration is a dictionary of load factor parameters.

        Returns:
            List of tokens where each token is a unique identifier for the calculation. The order of the tokens matches the order of the input parameters.
            * token: unique identifier for the calculation
        """

        # This is a v2 feature
        url = get_v2_url(f"{self.base_url}/loadfactor")

        # Saves the request and a unique token of each calculation/simulation
        tokens = []
        for i, configuration in enumerate(load_factor_configurations):
            creation_response = self._put_request(url, configuration)
            if 'token' in creation_response.keys():
                tokens.append(creation_response['token'])
                log.debug("Submitted a load factor calculation")
            else:
                log.warning(f"Could not create load factor calculation for configuration {i}: {configuration}")
                tokens.append(None)
        return tokens
    

    def get_load_factor_calculation(self, token: str):
        """
        V2 feature.
        Gets the status of a load factor calculation given its token.

        For calculation that is still running:
        - `status` - "Running"

        For a finished calculation:
        - `status` - "Complete"
        - `expiryTime` - Date and time of when the results will be deleted,
        - `results` - load factors

        For errored calculation:
        - `status` - "Errored"
        - `error` - a string explaining the error
        """
        url = get_v2_url(f"{self.base_url}/loadfactor")
        return self._get_request(f'{url}/{token}')


    def track_load_factor_calculation(self, tokens: List[str]) -> List[Dict]:
        """
        V2 feature
        Tracks the status of a load factor calculation/simulation given their token and
        returns the results of the simulations as soon as they finish running.

        Accepts a list of tokens of calculations and returns a list of results.
        The order of the results matches the order of the input parameters.
        Depending on the status of the calculation the result will have different keys:

        For finished calculations:
        - `parameters` - the parameters used for the calculation
        - `appliedParams` - smoothing coefficients and other parameters applied to the calculation
        - `typicalHourly` - typical hourly load factors
        - `weatherYearHourly` - hourly load factors for the weather year  
        
        For errored calculations:
        - `error` - a string explaining the error  
        
        For calculations that failed to be submitted:
        - `None`
        """
        
        results = [None] * len(tokens)
        leftToRun = tokens.copy()

        while len(leftToRun) > 0:
            time.sleep(1)
            log.debug("Checking load factor simulation status...")
            for token in leftToRun:
                i = tokens.index(token)

                # If the token is None then it was not created
                if token is None:
                    leftToRun.remove(token)
                
                response = self.get_load_factor_calculation(token)
                if response['status'] == "Errored":
                    leftToRun.remove(token)
                    results[i] = response['error']
                elif response['status'] == "Complete":
                    leftToRun.remove(token)
                    results[i] = response['result']
        return results
    

    def run_load_factors_in_batch(self, load_factor_configurations: List[Dict]) -> List[Dict]:
        """Perform multiple load factor calculations in parallel.

        See Also:
            `.AmunSession.get_region_details` to get region codes and available datasets for a point

        Args:
            list of load_factor_configurations where each load_factor_configuration is a dictionary of load factor parameters.

        Returns:
            List of dictionaries of this type. Order of the results matches the order of the input parameters:
            - `parameters` - the parameters used for the calculation
            - `appliedParams` - smoothing coefficients and other parameters applied to the calculation
            - `typicalHourly` - typical hourly load factors
            - `weatherYearHourly` - hourly load factors for the weather year  
        """
        # Step 1: Submit all the calculations/simulations
        tokens = self.submit_load_factor_calculations(load_factor_configurations)
        log.info(f"Submitted {len(tokens)} load factor calculations to perform. It will take several minutes to complete.")

        # Step 2: Wait for each simulation to finish
        results = self.track_load_factor_calculation(tokens)

        return results


    def run_load_factor_calculation(self, load_factor_configuration: Dict, version=1) -> Dict:
        """Calculate the load factor and wind speeds for a year given a start time and a location.

        See Also:
           `.AmunSession.get_region_details` to get region codes and available datasets for a point

        Args:
            load_factor_configuration: A dictionary of load factor parameters.
            version (defaults to 1): Version of the API to use for calculations (1 or 2).

        Returns:
            A Dictionary with the keys
            - `parameters` - the parameters used for the calculation
            - `appliedParams` - smoothing coefficients and other parameters applied to the calculation
            - `typicalHourly` - typical hourly load factors
            - `weatherYearHourly` - hourly load factors for the weather year
        """
        if version == 1:
            url = f"{self.base_url}/loadfactor"
            return self._put_request(url, load_factor_configuration)
        elif version == 2:
            return self.run_load_factors_in_batch([load_factor_configuration])[0]
        else:
            raise ValueError("Invalid version number: only versions 1 and 2 are allowed")


    def run_load_factors_for_parameters_batch(
        self, flow_parameters: List[FlowParameters], base_parameters: List[LoadFactorBaseParameters]
    ) -> List[Dict]:
        """Perform multiple load factor calculations in parallel by providing flow parameters and base parameters
            for each calculation.

        See Also:
            `.AmunSession.get_region_details` to get region codes and available datasets for a point

        Args:
            flow_parameters: The list of parameters specific to the calculation type
                * `aurora.amun.client.parameters.AverageWindSpeedParameters`
                * `aurora.amun.client.parameters.BuiltInWindParameters`
                * `aurora.amun.client.parameters.PowerDensityParameters`
                * `aurora.amun.client.parameters.WeibullParameters`
                * `aurora.amun.client.parameters.UploadedWindParameters`

            base_parameters: List of parameters required for all flows to the calculation type. These are applied to all the flow parameters

        Returns:
            List of dictionaries of this type. Order of the results matches the order of the input parameters:
            - `parameters` - the parameters used for the calculation
            - `appliedParams` - smoothing coefficients and other parameters applied to the calculation
            - `typicalHourly` - typical hourly load factors
            - `weatherYearHourly` - hourly load factors for the weather year 
        """
        assert_message = "The number of flow parameters must match the number of base parameters"
        assert len(flow_parameters) == len(base_parameters), assert_message

        requests = []
        for flow, base in zip(flow_parameters, base_parameters):
            # Create a request by combining the parameters
            request = {}
            request.update(vars(flow))
            request.update(vars(base))
            requests.append(request)
        return self.run_load_factors_in_batch(requests)


    def run_load_factor_for_parameters(
        self, flow_parameters: FlowParameters, base_parameters: LoadFactorBaseParameters, version=1
    ):
        """Calculate the load factor and wind speeds for a year given a start time and a location.

        See Also:
            `AmunSession.get_region_details` to get region codes and available datasets for a point

        Args:
            flow_parameters: The parameters specific to the calculation type
                - `aurora.amun.client.parameters.AverageWindSpeedParameters`
                - `aurora.amun.client.parameters.BuiltInWindParameters`
                - `aurora.amun.client.parameters.PowerDensityParameters`
                - `aurora.amun.client.parameters.WeibullParameters`
                - `aurora.amun.client.parameters.UploadedWindParameters`

            base_parameters (LoadFactorBaseParameters): The parameters required for all flows to the calculation type.
            version (defaults to 1): Version of the API to use for calculations (1 or 2).

        Returns:
            A Dictionary with the keys
            - **parameters** - the parameters used for the calculation
            - **appliedParams** - smoothing coefficients and other parameters applied to the calculation
            - **typicalHourly** - typical hourly load factors
            - **weatherYearHourly** - hourly load factors for the weather year 
        """

        # Create a request by combining the parameters
        request = {}
        request.update(vars(flow_parameters))
        request.update(vars(base_parameters))
        return self.run_load_factor_calculation(request, version)

    def get_valuations(self, searchText=None):
        url = f"{self.base_url}/valuations"
        if searchText == None:
            params = {}
        else:
            params = {"searchText": searchText}
        return self._get_request(url, params=params)

    def copy_valuation(self, valuation_id):
        url = f"{self.base_url}/valuations/{valuation_id}/copy"
        return self._post_request(url, {})

    def get_valuation_results(
        self, valuation_id, format, should_return_hourly_data, save_to=None
    ):
        """
        Gets the results of a valuation. Runs the valuation first if it has not been calculated yet.

        Args:
            valuation_id (number): The id of the valuation to get the results for.
            format (string): The format of the results. One of ("json", "gzip", "excel", "yearly", "legacy").
            should_return_hourly_data (bool): Set to true to return the hourly data for the valuation.
            save_to (string, optional): If given, the raw response is written to this file path
                (parent directories are created) and the path is returned instead of parsed JSON.
                Required for "excel", whose response is an .xlsx workbook rather than JSON.

        Returns:
            The parsed JSON results, or the path written to when **save_to** is given.
        """
        url = f"{self.base_url}/valuations/{valuation_id}/outputs"
        params = {"format": format}
        if should_return_hourly_data:
            params["hourlyData"] = True
        if save_to is None:
            return self._get_request(url, params=params, should_retry=True)

        accept = {"excel": "application/vnd.openxmlformats", "gzip": "application/gzip"}.get(format)
        content = self._get_bytes_request(url, params=params, should_retry=True, accept=accept)
        if format == "excel" and content.startswith(b"UEsDB"):
            # Fallback: the workbook arrived base64-encoded ("UEsDB" is base64 of the zip header "PK\x03\x04").
            content = base64.b64decode(content)
        Path(save_to).parent.mkdir(parents=True, exist_ok=True)
        with open(save_to, "wb") as file:
            file.write(content)
        log.debug(f"Saved valuation {valuation_id} '{format}' results to '{save_to}'")
        return save_to

    def download_loss_template(self, save_to):
        """Downloads the blank Amun Loss Template (.xlsx). Fill it in and upload it with
        `AmunSession.upload_loss_file` to apply time-varying losses.

        Args:
            save_to (string): The file path to write the workbook to (parent directories are created).

        Returns:
            The path written to.
        """
        url = f"{self.base_url}/losses/template"
        content = self._get_bytes_request(
            url, params={"format": "excel"}, accept="application/vnd.openxmlformats"
        )
        if content.startswith(b"UEsDB"):
            # Fallback: the workbook arrived base64-encoded ("UEsDB" is base64 of the zip header "PK\x03\x04").
            content = base64.b64decode(content)
        Path(save_to).parent.mkdir(parents=True, exist_ok=True)
        with open(save_to, "wb") as file:
            file.write(content)
        log.debug(f"Saved the Amun Loss Template to '{save_to}'")
        return save_to

    def upload_loss_file(self, file_path, name):
        """Uploads an Excel (.xlsx) loss file, based on the Amun Loss Template, for time-varying losses.

        The file's content is validated when a valuation using it runs, not on upload.
        Loss files are immutable: to change one, upload a new loss file and point the valuation at it.

        Args:
            file_path (string): Path to the .xlsx loss file (see `AmunSession.download_loss_template`).
            name (string): A human readable name. Must be unique among your non-deleted loss files.

        Returns:
            A dictionary with the loss file's **id** and **name**. Use the id as **lossFileId** on a valuation
            (see `AmunSession.create_valuation`).
        """
        url = f"{self.base_url}/losses/uploads"
        return self._post_file_request(url, file_path, params={"name": name})

    def get_loss_files(self):
        """Lists your loss files, newest first."""
        url = f"{self.base_url}/losses/uploads"
        return self._get_request(url)

    def download_loss_file(self, loss_file_id, save_to):
        """Downloads an uploaded loss file (.xlsx), exactly as it was uploaded.

        Deleted loss files can still be downloaded, since valuations may still reference them.

        Args:
            loss_file_id (string): The id of the loss file (see `AmunSession.get_loss_files`).
            save_to (string): The file path to write the workbook to (parent directories are created).

        Returns:
            The path written to.
        """
        url = f"{self.base_url}/losses/uploads/{loss_file_id}/download"
        content = self._get_bytes_request(url, accept="application/vnd.openxmlformats")
        if content.startswith(b"UEsDB"):
            # Fallback: the workbook arrived base64-encoded ("UEsDB" is base64 of the zip header "PK\x03\x04").
            content = base64.b64decode(content)
        Path(save_to).parent.mkdir(parents=True, exist_ok=True)
        with open(save_to, "wb") as file:
            file.write(content)
        log.debug(f"Saved loss file {loss_file_id} to '{save_to}'")
        return save_to

    def delete_loss_file(self, loss_file_id):
        """Deletes a loss file.

        Note:
            Valuations that use a deleted loss file can no longer be run.

        Args:
            loss_file_id (string): The id of the loss file to delete.
        """
        url = f"{self.base_url}/losses/uploads/{loss_file_id}"
        return self._del_request(url)

    def get_valuation_files(self, valuation_id):
        """Lists the additional full-horizon files produced for a valuation run with **fullHorizonMode**.

        The files are: site_out_granular.csv, site_out_hourly.csv, central_year_hourly.csv,
        central_year_granular.csv and, for valuations using a loss file, loss_schedule.csv.
        They are provided in the wind output model's raw format (two header rows, the second holding units).

        The valuation must already have been calculated (see `AmunSession.get_valuation_results`).

        Args:
            valuation_id (number): The id of the valuation.

        Returns:
            A list of dictionaries with **name** and **s3link**. Each link is a time-limited (90 second) download URL.
        """
        url = f"{self.base_url}/valuations/{valuation_id}/files"
        return self._get_request(url)["valuationFiles"]["files"]

    def download_valuation_files(self, valuation_id, out_dir, names=None):
        """Downloads the additional full-horizon files of a valuation (see `AmunSession.get_valuation_files`).

        Args:
            valuation_id (number): The id of the valuation.
            out_dir (string): Directory to write the files to. Created if it does not exist.
            names (list of string, optional): Only download these files. Defaults to all files.

        Returns:
            A list of the paths written.
        """
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        written = []
        for file in self.get_valuation_files(valuation_id):
            if names is not None and file["name"] not in names:
                continue
            response = requests.get(file["s3link"])
            response.raise_for_status()
            path = os.path.join(out_dir, file["name"])
            with open(path, "wb") as writer:
                writer.write(response.content)
            log.debug(f"Downloaded '{file['name']}' to '{path}'")
            written.append(path)
        return written

    def delete_valuation(self, valuation_id):
        """Deletes a valuation from Amun.

        Args:
            valuation_id (string): The id of the valuation to delete.
        """
        url = f"{self.base_url}/valuations/{valuation_id}"
        return self._del_request(url)

    def update_valuation(self, valuation):
        url = f"{self.base_url}/valuations/{valuation['id']}"
        return self._post_request(url, valuation)

    def send_production_for_calibration(self, valuation_id, generation):
        url = f"{self.base_url}/valuations/{valuation_id}/rawGeneration"
        return self._post_request(url, generation)

    def send_calibrated_production(self, valuation_id, generation):
        url = f"{self.base_url}/valuations/{valuation_id}/calibratedGeneration"
        return self._post_request(url, generation)

    def get_wind(self, lat, lon, year, dataset):
        """The parameters used for built in wind calculations (*era5*,*merra2*,*newa*).

        Note:
            Not all locations support all wind types and not all locations support Regional Reanalysis Correction.

        Args:
            latitude (float): The latitude of the point (-90 to 90).
            longitude (float): The latitude of the point (-180 to 180).
            year (number):The year to fetch wind data for.
            dataset (str): one of ("Era5","Merra2","NEWA").
        """
        url = f"{self.base_url}/wind/series"
        params = {"lat": lat, "lon": lon, "year": year, "dataset": dataset}
        return self._get_request(url, params=params)

    def get_wind_atlas(
        self, lat, lon, radius, numberOfTurbines, rotorDiameterInMeters, regionCode
    ):
        """The parameters used for built in wind calculations (*era5*,*merra2*,*newa*).

        Note:
            Not all locations are supported.

        Args:
            latitude (float): The latitude of the point (-90 to 90).
            longitude (float): The latitude of the point (-180 to 180).
            radius (int):The radius of the area to average wind speed over 0 to 1000.
            numberOfTurbines (int): If no radius specified this is required to allow the size of the windfarm to be estimated.
            rotorDiameterInMeters (int):The rotor diameter of the turbines used to calculate size of the windfarm from the number of turbines if None a default value is used.

        """
        url = f"{self.base_url}/wind/atlas/{regionCode}/averagewindspeed"
        params = {
            "lat": lat,
            "lon": lon,
            "radius": radius,
            "numberOfTurbines": numberOfTurbines,
            "rotorDiameterInMeters": rotorDiameterInMeters,
        }
        return self._get_request(url, params=params)

    def send_custom_wind(self, valuation_id, wind):
        url = f"{self.base_url}/valuations/{valuation_id}/wind"
        return self._post_request(url, wind)

    def get_windfarms(self, search):
        """Search for windfarms

        Args:
            search (string): Search term to filter by.

        """
        url = f"{self.base_url}/windfarms"
        params = {"search": search}
        return self._get_request(url, params=params)

    def get_windfarm(self, uuid):
        """Get windfarm by uuid

        Args:
            search (uuid): uuid of windfarm to get.

        """
        url = f"{self.base_url}/windfarms/{uuid}"
        return self._get_request(url)
